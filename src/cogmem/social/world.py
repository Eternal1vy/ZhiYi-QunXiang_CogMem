from __future__ import annotations

import json
import random
from dataclasses import asdict, replace
from datetime import datetime, timezone
from pathlib import Path
from statistics import fmean, pvariance

from ..clock import ManualClock
from ..core import CoreConfig
from ..embeddings import HashingEmbedder
from ..kernel import Kernel
from ..llm import MockLLM
from ..memory.store import SQLiteStore
from ..personas import make_profile
from ..types import Affect
from .types import ClaimState, Message, SocialConfig, SocialSummary, TraceRow

ROLE_BY_NAME = {
    "A": "source",
    "B": "skeptic",
    "C": "authority",
    "D": "connector",
    "E": "bystander",
}
COLOR_BY_NAME = {
    "A": "#E05A5A",
    "B": "#D9A35A",
    "C": "#4A90D9",
    "D": "#5AAE8A",
    "E": "#7A9A5A",
}
POSITION_BY_NAME = {
    "A": (120, 90),
    "B": (250, 120),
    "C": (380, 90),
    "D": (190, 220),
    "E": (330, 220),
}


def _clip(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


class SocialAgent:
    """One cognitive agent plus a per-claim social belief book."""

    def __init__(
        self,
        name: str,
        *,
        belief: float,
        trust: dict[str, float],
        kernel: Kernel,
        rng_seed: int = 0,
        claim_id: str = "rumor_1",
        role: str = "member",
        color: str = "#888888",
        group_id: str = "",
        reach: float = 1.0,
        credibility: float = 1.0,
        voice: float = 1.0,
        privacy_concern: float = 0.5,
        behavior: str = "stay",
        trust_in_company: float = 0.5,
        behavior_threshold: float = 0.55,
        institution_role: str = "",
    ) -> None:
        self.name = name
        self.claim_id = claim_id
        self.role = role
        self.institution_role = institution_role
        self.color = color
        self.group_id = group_id
        self.reach = _clip(reach)
        self.credibility = _clip(credibility)
        self.voice = _clip(voice)
        self.privacy_concern = _clip(privacy_concern)
        self.behavior = behavior
        self.trust_in_company = _clip(trust_in_company)
        self.behavior_threshold = behavior_threshold
        self.trust = dict(trust)
        self.kernel = kernel
        self.rng = random.Random(rng_seed)
        self.prebunked = False
        self.seen: set[str] = set()
        self.last_forward_round = -10
        self.last_reply = ""
        self.claims: dict[str, ClaimState] = {
            claim_id: ClaimState(
                claim_id=claim_id,
                belief=belief,
                confidence=0.4,
                prior=belief,
                source_trust=0.5,
            )
        }

    @property
    def influence(self) -> float:
        """Per-agent public voice weight: reach x credibility x voice."""
        return round(self.reach * self.credibility * self.voice, 6)

    @property
    def belief(self) -> float:
        return self.claim().belief

    @belief.setter
    def belief(self, value: float) -> None:
        self.claim().belief = _clip(value, -1.0, 1.0)

    def claim(self, claim_id: str | None = None) -> ClaimState:
        key = claim_id or self.claim_id
        if key not in self.claims:
            self.claims[key] = ClaimState(claim_id=key)
        return self.claims[key]

    def _micro_macro_gain(self, cfg: SocialConfig, message: Message) -> float:
        """Micro-to-macro gain from affect and retrieval.

        With coupling on, high arousal/uncertainty biases belief updates toward
        threat-supporting messages and away from corrections.  Retrieval
        priming additionally scales the update.  The default 0.0 keeps the
        original social-layer behaviour unchanged.
        """
        if cfg.micro_macro_coupling <= 0.0:
            return 1.0
        state = self.kernel.state
        affect = 0.5 * _clip(state.arousal) + 0.5 * _clip(state.uncertainty)
        direction = 1.0 if message.stance >= 0.5 else -1.0
        affect_gain = 1.0 + cfg.micro_macro_coupling * direction * (affect - 0.5)
        priming = 0.0
        if self.kernel.last_retrieval is not None:
            priming = float(self.kernel.last_retrieval.priming_strength)
        memory_gain = 1.0 + 0.5 * cfg.micro_macro_coupling * (priming - 0.5)
        return _clip(affect_gain * memory_gain, 0.5, 1.5)

    def receive(
        self, message: Message, cfg: SocialConfig, round_no: int
    ) -> tuple[float, float, float]:
        claim = self.claim(message.claim_id)
        before = claim.belief
        trust = self.trust.get(message.sender, 0.2)
        if cfg.micro_macro_coupling > 0.0:
            # Claim/message-specific retrieval feeds the micro->macro gain.
            self.kernel.recall(message.text, scene=message.channel)
        if self.institution_role and message.sender_role == self.institution_role:
            # Institution voices are never trusted more than the receiver's own
            # trust_in_company (capped below) and move that trust afterwards.
            trust = min(trust, self.trust_in_company)
        credibility = message.sender_credibility if message.sender_credibility is not None else message.credibility
        if message.kind == "prebunk":
            self.prebunked = True
        elif (
            self.prebunked
            and (
                message.kind in ("rumor", "media")
                or message.sdqc == "Support"
            )
        ):
            credibility *= 0.4
        weight = cfg.belief_alpha * trust * credibility
        if cfg.confirmation_bias > 0:
            # Exploratory: belief-confirming messages keep full weight;
            # contradictory Support/Deny/rumor is discounted.
            if message.kind == "rumor" and before > 0.5 and message.stance < before:
                weight *= max(0.10, 1.0 - cfg.confirmation_bias * 2 * (before - 0.5))
            elif message.sdqc == "Support" and before < 0.5:
                weight *= max(0.10, 1.0 - cfg.confirmation_bias * 2 * (0.5 - before))
            elif message.sdqc == "Deny" and before > 0.5:
                weight *= max(0.10, 1.0 - cfg.confirmation_bias * 2 * (before - 0.5))
        weight *= self._micro_macro_gain(cfg, message)
        weight *= 1.0 + self.rng.uniform(-0.08, 0.08)
        if self.institution_role and message.sender_role == self.institution_role:
            if message.kind in ("debunk", "announcement", "comment"):
                self.trust_in_company = _clip(self.trust_in_company + 0.03 * credibility)
            elif message.kind == "rumor":
                self.trust_in_company = _clip(self.trust_in_company - 0.02 * credibility)
        # PHEME-style Comment/Query are not evidence for the claim; they
        # should not move belief.  Support/Deny and legacy messages do update.
        updates_belief = message.sdqc not in ("Comment", "Query")
        if updates_belief:
            claim.belief = _clip(before + weight * (message.stance - before))
            claim.confidence = _clip(claim.confidence + 0.02 * trust * credibility)
        claim.source_trust = trust
        claim.last_update_round = round_no
        claim.evidence.append(
            {
                "round": round_no,
                "sender": message.sender,
                "kind": message.kind,
                "stance": message.stance,
                "credibility": credibility,
                "trust": trust,
            }
        )
        claim.evidence = claim.evidence[-50:]
        if message.kind == "rumor":
            observed = Affect(valence=-0.55, arousal=0.6, uncertainty=0.45)
        elif message.kind == "debunk":
            observed = Affect(valence=-0.1, arousal=0.3, uncertainty=0.35)
        else:
            observed = Affect(valence=-0.2, arousal=0.4, uncertainty=0.3)
        self.last_reply = self.kernel.step(
            f"{message.sender}说：{message.text}",
            scene=message.channel,
            observed_affect=observed,
        ).text
        return before, claim.belief, trust

    def maybe_forward(
        self, cfg: SocialConfig, round_no: int
    ) -> list[tuple[str, float]]:
        claim = self.claim()
        if claim.belief < cfg.expression_threshold:
            return []
        if round_no - self.last_forward_round < 2:
            return []
        recipients = [
            name
            for name, trust in sorted(self.trust.items(), key=lambda kv: (-kv[1], kv[0]))
            if name != self.name and trust >= 0.4
        ][: cfg.max_recipients]
        if not recipients:
            return []
        self.last_forward_round = round_no
        return [(name, claim.belief) for name in recipients]


class MultiAgentWorld:
    def __init__(
        self,
        agents: list[SocialAgent],
        cfg: SocialConfig,
        *,
        trust: dict[tuple[str, str], float] | None = None,
    ) -> None:
        self.agents = {a.name: a for a in agents}
        self.cfg = cfg
        self.trust = trust or {}
        self.messages: list[Message] = []
        self.trace: list[TraceRow] = []
        self.summary: list[SocialSummary] = []
        self._seq = 0

    def _id(self, prefix: str = "msg") -> str:
        self._seq += 1
        return f"{prefix}_{self._seq:04d}"

    def _schedule(self, message: Message) -> None:
        self.messages.append(message)

    def _seed(self) -> None:
        a = self.agents[self.cfg.seed_agent]
        a.last_forward_round = 1
        if a.claim(self.cfg.claim_id).belief < 0.82:
            a.claim(self.cfg.claim_id).belief = 0.82
        targets = [n for n in self.agents if n != a.name][:2]
        self._schedule(
            Message(
                id=self._id("seed"),
                round=1,
                sender=a.name,
                recipients=tuple(targets),
                text="听说公司要裁员，名单已经定了，别告诉别人。",
                claim_id=self.cfg.claim_id,
                variant="v1",
                stance=0.9,
                credibility=self.cfg.rumor_credibility,
                kind="rumor",
                visibility="private",
                channel="dm",
            )
        )

    def _prebunk(self) -> None:
        self._schedule(
            Message(
                id=self._id("prebunk"),
                round=1,
                sender=self.cfg.authority,
                recipients=tuple(n for n in self.agents if n != self.cfg.authority),
                text="先提醒：最近关于裁员的传言没有可靠来源，别急着转发。",
                claim_id=self.cfg.claim_id,
                variant="v1",
                stance=0.0,
                credibility=self.cfg.prebunk_credibility,
                kind="prebunk",
                visibility="public",
                channel="office",
            )
        )

    def _debunk(self, round_no: int) -> None:
        self._schedule(
            Message(
                id=self._id("debunk"),
                round=round_no,
                sender=self.cfg.authority,
                recipients=tuple(n for n in self.agents if n != self.cfg.authority),
                text="已经核实：裁员名单是假的，HR 没有发布任何通知。",
                claim_id=self.cfg.claim_id,
                variant="v1",
                stance=0.0,
                credibility=self.cfg.correction_credibility,
                kind="debunk",
                visibility="public",
                channel="office",
            )
        )

    def _forward(self, round_no: int) -> tuple[int, set[str]]:
        created = 0
        forwarded: set[str] = set()
        for agent in self.agents.values():
            targets = agent.maybe_forward(self.cfg, round_no)
            if targets:
                forwarded.add(agent.name)
            for recipient, stance in targets:
                self._schedule(
                    Message(
                        id=self._id("fwd"),
                        round=round_no + 1,
                        sender=agent.name,
                        recipients=(recipient,),
                        text="我也听说了裁员的事，好像是真的。",
                        claim_id=self.cfg.claim_id,
                        variant="v1",
                        stance=stance,
                        credibility=0.55,
                        kind="rumor",
                        visibility="private",
                        channel="dm",
                    )
                )
                created += 1
        return created, forwarded

    def _summary(self, round_no: int, processed: int, shares: int) -> None:
        beliefs = [a.belief for a in self.agents.values()]
        self.summary.append(
            SocialSummary(
                condition=self.cfg.condition,
                seed=self.cfg.seed,
                round=round_no,
                believers=sum(1 for b in beliefs if b >= 0.6),
                mean_belief=round(fmean(beliefs), 6),
                variance=round(pvariance(beliefs), 6),
                total_shares=shares,
                messages_processed=processed,
            )
        )

    def run(self) -> tuple[list[TraceRow], list[SocialSummary]]:
        if self.cfg.condition == "prebunk":
            self._prebunk()
        self._seed()
        total_shares = 0
        for round_no in range(1, self.cfg.rounds + 1):
            inbox = [m for m in self.messages if m.round == round_no]
            processed = 0
            for message in inbox:
                targets = (
                    tuple(self.agents)
                    if message.visibility == "public"
                    else message.recipients
                )
                for recipient in targets:
                    agent = self.agents.get(recipient)
                    if agent is None or agent.name == message.sender or message.id in agent.seen:
                        continue
                    agent.seen.add(message.id)
                    before, after, trust = agent.receive(message, self.cfg, round_no)
                    self.trace.append(
                        TraceRow(
                            condition=self.cfg.condition,
                            seed=self.cfg.seed,
                            round=round_no,
                            agent=agent.name,
                            sender=message.sender,
                            message_id=message.id,
                            kind=message.kind,
                            claim_id=message.claim_id,
                            variant=message.variant,
                            visibility=message.visibility,
                            channel=message.channel,
                            text=message.text,
                            belief_before=round(before, 6),
                            belief_after=round(after, 6),
                            confidence=round(agent.claim(message.claim_id).confidence, 6),
                            trust=round(trust, 6),
                            valence=round(agent.kernel.state.valence, 6),
                            arousal=round(agent.kernel.state.arousal, 6),
                            forwarded=False,
                            silent=True,
                        )
                    )
                    processed += 1
            shares, forwarded = self._forward(round_no)
            for i, row in enumerate(self.trace):
                if row.round == round_no and row.agent in forwarded:
                    self.trace[i] = replace(row, forwarded=True, silent=False)
            total_shares += shares
            if self.cfg.condition == "debunk" and round_no == self.cfg.correction_round:
                self._debunk(round_no + 1)
            self._summary(round_no, processed, total_shares)
        return self.trace, self.summary

    def export_trace_jsonl(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as fh:
            for row in self.trace:
                fh.write(json.dumps(asdict(row), ensure_ascii=False) + "\n")

    def export_world_json(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        agents = []
        for name, agent in self.agents.items():
            x, y = POSITION_BY_NAME.get(name, (100, 100))
            agents.append(
                {
                    "id": name,
                    "role": agent.role,
                    "color": agent.color,
                    "x": x,
                    "y": y,
                    "claim_id": self.cfg.claim_id,
                    "belief": round(agent.belief, 6),
                }
            )
        edges = []
        for name, agent in self.agents.items():
            for recipient, weight in agent.trust.items():
                if recipient in self.agents:
                    edges.append([name, recipient, weight])
        path.write_text(
            json.dumps(
                {"agents": agents, "edges": edges, "rooms": ["office"]},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )


def make_agents(seed: int = 0) -> list[SocialAgent]:
    names = ["A", "B", "C", "D", "E"]
    trust = {
        "A": {"B": 0.8, "C": 0.7, "D": 0.45, "E": 0.5},
        "B": {"A": 0.65, "D": 0.7, "C": 0.4, "E": 0.5},
        "C": {"A": 0.6, "D": 0.5, "E": 0.6, "B": 0.4},
        "D": {"B": 0.6, "C": 0.5, "E": 0.7, "A": 0.4},
        "E": {"A": 0.5, "B": 0.6, "C": 0.6, "D": 0.8},
    }
    initial = {"A": 0.15, "B": 0.2, "C": 0.25, "D": 0.2, "E": 0.1}
    agents = []
    for i, name in enumerate(names):
        profile = make_profile("balanced")
        kernel = Kernel(
            profile.personality,
            core_config=CoreConfig(),
            store=SQLiteStore(":memory:"),
            embedder=HashingEmbedder(64),
            llm=MockLLM(),
            clock=ManualClock(datetime(2026, 1, 5, 9, tzinfo=timezone.utc)),
            agent_id=f"social-{seed}-{name}",
            seed=seed * 10 + i,
        )
        agents.append(
            SocialAgent(
                name,
                belief=initial[name],
                trust=trust[name],
                kernel=kernel,
                rng_seed=seed * 10 + i,
                role=ROLE_BY_NAME[name],
                color=COLOR_BY_NAME[name],
            )
        )
    return agents


def close_agents(agents: list[SocialAgent]) -> None:
    for agent in agents:
        agent.kernel.store.close()

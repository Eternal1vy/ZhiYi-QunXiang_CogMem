"""Base runtime for a multi-agent society.

This is deliberately separate from ``MultiAgentWorld``:

- ``SocialKernel`` owns population composition, group identity, per-agent
  reach/voice, emotion distribution, public-media records, and snapshots;
- ``MultiAgentWorld`` remains the scripted/rumour scenario runner.

The single-agent ``Kernel`` remains the micro-level cognitive substrate.
"""

from __future__ import annotations

import json
import random
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field, replace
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
from .types import Message, SocialConfig, TraceRow
from .metrics import sdqc
from .world import SocialAgent

START = datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)


@dataclass(frozen=True)
class GroupSpec:
    group_id: str
    label: str
    role: str = "member"
    count: int = 1
    reach: float = 0.3
    credibility: float = 0.5
    voice: float = 0.5
    privacy_concern: float = 0.5
    initial_belief: float = 0.2
    initial_affect: Affect = field(default_factory=Affect)
    initial_behavior: str = "stay"
    trust: dict[str, float] = field(default_factory=dict)
    color: str = "#888888"
    belief_sd: float = 0.08
    affect_sd: float = 0.08
    trust_sd: float = 0.06
    privacy_sd: float = 0.08
    behavior_threshold: float = 0.55
    peer_pressure: float = 0.10
    within_degree: int = 2
    between_degree: int = 1


@dataclass(frozen=True)
class MediaOutlet:
    outlet_id: str
    label: str
    kind: str = "media"
    reach: float = 0.5
    credibility: float = 0.5

    @property
    def influence(self) -> float:
        return round(self.reach * self.credibility, 6)


@dataclass(frozen=True)
class PublicRecord:
    record_id: str
    round: int
    timestamp: datetime
    outlet_id: str
    outlet_label: str
    content: str
    claim_id: str
    stance: float
    credibility: float
    reach: float
    influence: float
    kind: str = "media"
    source_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class ExpressionRecord:
    expression_id: str
    round: int
    timestamp: datetime
    sender: str
    sender_role: str
    kind: str
    sdqc: str
    stance: float
    visibility: str
    channel: str
    influence: float
    text: str


@dataclass(frozen=True)
class GroupSnapshot:
    group_id: str
    label: str
    role: str
    count: int
    reach: float
    credibility: float
    voice: float
    influence: float
    belief_mean: float
    belief_variance: float
    valence_mean: float
    valence_variance: float
    arousal_mean: float
    arousal_variance: float
    uncertainty_mean: float
    uncertainty_variance: float
    trust_company_mean: float
    behavior_counts: dict[str, int]


def _clip(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


class SocialNetwork:
    """Explicit within-group and between-group edges (deterministic)."""

    def __init__(
        self,
        agents: dict[str, SocialAgent],
        groups: dict[str, GroupSpec],
        seed: int = 0,
    ) -> None:
        self.edges: set[tuple[str, str]] = set()
        self._neighbors: dict[str, set[str]] = defaultdict(set)
        rng = random.Random(seed)
        members = defaultdict(list)
        for agent in agents.values():
            members[agent.group_id].append(agent.name)
        for group in groups.values():
            names = sorted(members[group.group_id])
            n = len(names)
            for i, name in enumerate(names):
                for k in range(1, min(group.within_degree, n - 1) + 1):
                    self._add(name, names[(i + k) % n])
        # Between-group edges: trust > .5 -> connect a small number of reps.
        group_ids = list(groups)
        for i, gid in enumerate(group_ids):
            for other in group_ids[i + 1 :]:
                g = groups[gid]
                g_other = groups[other]
                if max(
                    g.trust.get(other, 0.5),
                    g_other.trust.get(gid, 0.5),
                ) <= 0.5:
                    continue
                left = sorted(members[gid])
                right = sorted(members[other])
                for k in range(min(g.between_degree, len(left), len(right))):
                    self._add(left[k], right[k])
        # Make sure every agent has at least one neighbor when possible.
        for name in agents:
            if not self._neighbors[name]:
                others = [n for n in agents if n != name]
                if others:
                    self._add(name, rng.choice(sorted(others)))

    def _add(self, a: str, b: str) -> None:
        if a == b:
            return
        key = (a, b) if a < b else (b, a)
        self.edges.add(key)
        self._neighbors[a].add(b)
        self._neighbors[b].add(a)

    def neighbors(self, name: str) -> set[str]:
        return set(self._neighbors.get(name, set()))

    def edge_list(self) -> list[tuple[str, str]]:
        return sorted(self.edges)


class SocialKernel:
    """Minimal fixed-stop society kernel.

    Fixed stages:

    start_round -> deliver -> publish -> aggregate -> snapshot

    The kernel does not change facts; it records public media and aggregates
    group-level belief/emotion/behavior/influence.
    """

    def __init__(
        self,
        groups: list[GroupSpec],
        config: SocialConfig | None = None,
        *,
        outlets: list[MediaOutlet] | None = None,
        clock: ManualClock | None = None,
        seed: int = 0,
    ) -> None:
        if not groups:
            raise ValueError("at least one group is required")
        if any(g.count < 1 for g in groups):
            raise ValueError("group count must be >= 1")
        if len({g.group_id for g in groups}) != len(groups):
            raise ValueError("group_id must be unique")

        self.config = config or SocialConfig(seed=seed)
        self.claim_id = self.config.claim_id
        self.groups = {g.group_id: g for g in groups}
        self.outlets = {o.outlet_id: o for o in (outlets or [])}
        self.clock = clock or ManualClock(START)
        self.round = 0
        self.public_channel_closed = False
        self.public_records: list[PublicRecord] = []
        self.expressions: list[ExpressionRecord] = []
        self.trace: list[TraceRow] = []
        self.pending: list[Message] = []
        self.public_pending: list[Message] = []
        self.media_agenda: dict[str, dict[str, float]] = {}
        self._seq = 0
        self._expression_ids: set[str] = set()
        self._rng = random.Random(seed)
        self.agents: dict[str, SocialAgent] = self._build_agents(seed)
        self.network = SocialNetwork(self.agents, self.groups, seed=seed)

    # ------------------------------------------------------------- population
    def _build_agents(self, seed: int) -> dict[str, SocialAgent]:
        agents: dict[str, SocialAgent] = {}
        index = 0
        for group in self.groups.values():
            for i in range(group.count):
                name = f"{group.group_id}-{i + 1}"
                rng = random.Random(seed * 1000 + index)
                profile = make_profile("balanced")
                kernel = Kernel(
                    profile.personality,
                    core_config=CoreConfig(),
                    store=SQLiteStore(":memory:"),
                    embedder=HashingEmbedder(64),
                    llm=MockLLM(),
                    clock=ManualClock(self.clock.now()),
                    agent_id=f"society-{seed}-{name}",
                    seed=seed * 100 + index,
                )
                belief = _clip(group.initial_belief + rng.gauss(0.0, group.belief_sd))
                affect = group.initial_affect
                kernel.state = Affect(
                    valence=_clip(affect.valence + rng.gauss(0.0, group.affect_sd), -1.0, 1.0),
                    arousal=_clip(affect.arousal + rng.gauss(0.0, group.affect_sd), 0.0, 1.0),
                    uncertainty=_clip(affect.uncertainty + rng.gauss(0.0, group.affect_sd)),
                )
                agents[name] = SocialAgent(
                    name,
                    belief=belief,
                    trust={},
                    kernel=kernel,
                    rng_seed=seed * 100 + index,
                    claim_id=self.claim_id,
                    role=group.role,
                    color=group.color,
                    group_id=group.group_id,
                    reach=group.reach,
                    credibility=group.credibility,
                    voice=group.voice,
                    privacy_concern=_clip(group.privacy_concern + rng.gauss(0.0, group.privacy_sd)),
                    behavior=group.initial_behavior,
                    trust_in_company=_clip(
                        group.trust.get("C", 0.5) + rng.gauss(0.0, group.trust_sd)
                    ),
                    behavior_threshold=_clip(
                        group.behavior_threshold + rng.gauss(0.0, 0.05)
                    ),
                )
                index += 1

        # Replicate group-level trust to concrete agent recipients.
        for group in self.groups.values():
            for agent in (a for a in agents.values() if a.group_id == group.group_id):
                for target in agents.values():
                    default = 0.7 if target.group_id == group.group_id else 0.5
                    agent.trust[target.name] = _clip(
                        group.trust.get(target.group_id, default)
                        + agent.rng.gauss(0.0, group.trust_sd)
                    )
                for outlet in self.outlets.values():
                    agent.trust[outlet.outlet_id] = _clip(outlet.credibility)
        return agents

    # ------------------------------------------------------------------ stages
    def start_round(self) -> int:
        self.round += 1
        return self.round

    def _id(self, prefix: str) -> str:
        self._seq += 1
        return f"{prefix}_{self._seq:04d}"

    def deliver(self, message: Message) -> list[TraceRow]:
        if message.timestamp is None:
            message = replace(message, timestamp=self.clock.now())
        if message.sender in self.agents:
            sender = self.agents[message.sender]
            updates = {"sender_role": sender.role}
            if message.sender_credibility is None:
                updates["sender_credibility"] = sender.credibility
            if message.sender_influence == 1.0:
                updates["sender_influence"] = sender.influence
            message = replace(message, **updates)
        if message.id not in self._expression_ids and (
            message.sender in self.agents or message.sender in self.outlets
        ):
            self._expression_ids.add(message.id)
            self.expressions.append(
                ExpressionRecord(
                    expression_id=message.id,
                    round=self.round,
                    timestamp=message.timestamp,
                    sender=message.sender,
                    sender_role=message.sender_role or "",
                    kind=message.kind,
                    sdqc=message.sdqc or sdqc(message.kind, message.stance),
                    stance=message.stance,
                    visibility=message.visibility,
                    channel=message.channel,
                    influence=message.sender_influence,
                    text=message.text,
                )
            )
        targets = (
            tuple(self.agents)
            if message.visibility == "public"
            else message.recipients
        )
        rows: list[TraceRow] = []
        for receiver in targets:
            agent = self.agents.get(receiver)
            if agent is None or agent.name == message.sender or message.id in agent.seen:
                continue
            if (
                self.config.selective_exposure > 0
                and agent.belief >= 0.60
                and message.stance < 0.50
            ):
                continue
            agent.seen.add(message.id)
            before, after, trust = agent.receive(message, self.config, self.round)
            row = TraceRow(
                condition=self.config.condition,
                seed=self.config.seed,
                round=self.round,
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
            self.trace.append(row)
            rows.append(row)
        return rows

    def publish(
        self,
        outlet_id: str,
        content: str,
        *,
        claim_id: str | None = None,
        stance: float = 0.0,
        credibility: float | None = None,
        kind: str = "media",
        source_ids: tuple[str, ...] = (),
        deliver: bool = True,
        sdqc: str | None = None,
    ) -> PublicRecord:
        outlet = self.outlets.get(outlet_id)
        if outlet is None:
            raise KeyError(f"unknown outlet {outlet_id!r}")
        effective_credibility = (
            outlet.credibility if credibility is None else float(credibility)
        )
        agenda_value = self.media_agenda.get(outlet.outlet_id, {}).get(
            claim_id or self.claim_id, 0.0
        )
        effective_reach = _clip(outlet.reach + 0.15 * agenda_value)
        record = PublicRecord(
            record_id=self._id("rec"),
            round=self.round,
            timestamp=self.clock.now(),
            outlet_id=outlet.outlet_id,
            outlet_label=outlet.label,
            content=content,
            claim_id=claim_id or self.claim_id,
            stance=stance,
            credibility=effective_credibility,
            reach=effective_reach,
            influence=round(effective_reach * effective_credibility, 6),
            kind=kind,
            source_ids=source_ids,
        )
        self.public_records.append(record)
        agenda = self.media_agenda.setdefault(outlet.outlet_id, {})
        agenda[record.claim_id] = min(
            1.0, agenda.get(record.claim_id, 0.0) + 0.2 * max(0.0, abs(stance))
        )
        if deliver:
            count = max(
                1, min(len(self.agents), round(effective_reach * len(self.agents)))
            )
            audience = tuple(self._rng.sample(sorted(self.agents), count))
            self.deliver(
                Message(
                    id=self._id("media"),
                    round=self.round,
                    sender=outlet.outlet_id,
                    recipients=audience,
                    text=content,
                    claim_id=record.claim_id,
                    stance=stance,
                    credibility=record.credibility,
                    kind=kind,
                    visibility="media",
                    channel=outlet.kind,
                    timestamp=record.timestamp,
                    sender_influence=record.influence,
                    sender_credibility=record.credibility,
                    sender_role=outlet.kind,
                    sdqc=sdqc,
                )
            )
        return record

    def run_round(
        self,
        messages: list[Message] | tuple[Message, ...] = (),
        media: list[dict[str, object]] | tuple[dict[str, object], ...] = (),
    ) -> dict[str, object]:
        self.start_round()
        queued, self.pending = self.pending, []
        queued_public, self.public_pending = self.public_pending, []
        for message in [*queued, *queued_public, *messages]:
            self.deliver(message)
        for item in media:
            self.publish(
                str(item["outlet_id"]),
                str(item["content"]),
                claim_id=item.get("claim_id") or self.claim_id,
                stance=float(item.get("stance", 0.0)),
                credibility=item.get("credibility"),
                kind=str(item.get("kind", "media")),
                deliver=bool(item.get("deliver", True)),
                sdqc=item.get("sdqc"),
            )
        self.apply_group_norms()
        self.apply_behavior_policy()
        if self.config.auto_forward:
            self.pending = self._queue_forwards()
        self.public_pending = self.apply_public_expressions()
        return self.snapshot()

    def apply_group_norms(self) -> None:
        by_group: dict[str, list[SocialAgent]] = defaultdict(list)
        for agent in self.agents.values():
            by_group[agent.group_id].append(agent)
        for gid, members in by_group.items():
            group = self.groups[gid]
            group_mean = fmean(a.belief for a in members)
            for agent in members:
                peers = [self.agents[n] for n in self.network.neighbors(agent.name) if n in self.agents]
                peer_mean = fmean(a.belief for a in peers) if peers else group_mean
                target = 0.5 * group_mean + 0.5 * peer_mean
                agent.claim().belief = _clip(
                    agent.belief + group.peer_pressure * (target - agent.belief)
                )
                if self.config.micro_macro_coupling > 0.0:
                    # Macro -> micro: normative disagreement increases
                    # uncertainty in the agent's own Kernel state.
                    disagreement = abs(agent.belief - target)
                    agent.kernel.state = agent.kernel.state.model_copy(
                        update={
                            "uncertainty": _clip(
                                agent.kernel.state.uncertainty
                                + 0.1
                                * self.config.micro_macro_coupling
                                * disagreement
                            )
                        }
                    )

    def apply_behavior_policy(self) -> None:
        for agent in self.agents.values():
            if agent.role != "heavy_user":
                continue
            if agent.behavior == "disabled":
                # Behaviour is sticky; the fact that the company later clarifies
                # does not immediately restore the feature.
                agent.trust_in_company = _clip(agent.trust_in_company - 0.005)
                continue
            peers = [self.agents[n] for n in self.network.neighbors(agent.name) if n in self.agents]
            peer_disabled = (
                sum(1 for a in peers if a.behavior == "disabled") / len(peers)
                if peers
                else 0.0
            )
            risk = (
                0.45 * agent.belief
                + 0.25 * (1.0 - agent.trust_in_company)
                + 0.15 * agent.kernel.state.arousal
                + 0.15 * peer_disabled
            )
            if risk >= agent.behavior_threshold:
                agent.behavior = "disabled"

    def apply_public_expressions(self) -> list[Message]:
        """Generate public SDQC expressions for the next round.

        Private auto-forwarding remains a separate mechanism.  This stage is
        what makes PHEME/RumourEval alignment sample sizes comparable.
        """
        base = self.config.base_public_rate
        if base <= 0 or self.public_channel_closed:
            return []
        role_gate = {
            "engineer": 0.80,
            "journalist": 1.00,
            "company": 0.80,
            "heavy_user": 0.50,
            "analyst": 0.80,
        }
        queued: list[Message] = []
        for agent in self.agents.values():
            if agent.behavior == "disabled":
                continue
            p_post = base * (0.5 + 0.5 * agent.voice) * role_gate.get(agent.role, 0.6)
            if agent.rng.random() >= p_post:
                continue
            label = self._public_sdqc(agent)
            text = {
                "Support": "我也倾向于相信这个说法。",
                "Deny": "我认为这不是真的。",
                "Query": "有更多证据吗？",
                "Comment": "我还在观察。",
            }[label]
            count = max(1, round(agent.reach * len(self.agents)))
            audience = tuple(
                self._rng.sample(sorted(self.agents), min(count, len(self.agents)))
            )
            stance = {
                "Support": agent.belief,
                "Deny": 0.0,
                "Query": 0.5,
                "Comment": agent.belief,
            }[label]
            queued.append(
                Message(
                    id=self._id("pub"),
                    round=self.round + 1,
                    sender=agent.name,
                    recipients=audience,
                    text=text,
                    claim_id=self.claim_id,
                    stance=stance,
                    credibility=agent.credibility,
                    kind="comment",
                    visibility="post",
                    channel="public",
                    timestamp=self.clock.now(),
                    sender_influence=agent.influence,
                    sender_credibility=agent.credibility,
                    sender_role=agent.role,
                    sdqc=label,
                )
            )
        return queued

    def close_public_channel(self) -> None:
        """Platform takedown: stop generating public expressions from now on.

        Private forwarding, media and one-to-one delivery keep running; only the
        public expression channel (agent posts to the public audience) is cut.
        """
        self.public_channel_closed = True

    def _public_sdqc(self, agent: SocialAgent) -> str:
        if agent.trust_in_company < 0.40 and agent.belief >= 0.55:
            return "Support"
        if agent.trust_in_company >= 0.55 and agent.belief <= 0.45:
            return "Deny"
        if agent.kernel.state.uncertainty >= 0.55:
            return "Query"
        return "Comment"

    def _queue_forwards(self) -> list[Message]:
        queued: list[Message] = []
        for agent in self.agents.values():
            if agent.behavior == "disabled":
                continue
            if agent.belief < self.config.forward_threshold:
                continue
            if self.round - agent.last_forward_round < 2:
                continue
            neighbors = [
                self.agents[n]
                for n in sorted(self.network.neighbors(agent.name))
                if n in self.agents
            ]
            targets = sorted(
                neighbors, key=lambda a: (-agent.trust.get(a.name, 0.0), a.name)
            )[: self.config.max_recipients]
            targets = tuple(a.name for a in targets if agent.trust.get(a.name, 0.0) >= 0.4)
            if not targets:
                continue
            agent.last_forward_round = self.round
            queued.append(
                Message(
                    id=self._id("fwd"),
                    round=self.round + 1,
                    sender=agent.name,
                    recipients=targets,
                    text="我也听说了这件事，群里还在传。",
                    claim_id=self.claim_id,
                    stance=agent.belief,
                    credibility=0.55,
                    kind="rumor",
                    visibility="private",
                    channel="network",
                    timestamp=self.clock.now(),
                    sender_influence=agent.influence,
                    sender_credibility=agent.credibility,
                    sender_role=agent.role,
                )
            )
        return queued

    # ---------------------------------------------------------------- metrics
    def group_snapshots(self) -> list[GroupSnapshot]:
        by_group: dict[str, list[SocialAgent]] = defaultdict(list)
        for agent in self.agents.values():
            by_group[agent.group_id].append(agent)
        out: list[GroupSnapshot] = []
        for group in self.groups.values():
            members = by_group[group.group_id]
            beliefs = [a.belief for a in members]
            valence = [a.kernel.state.valence for a in members]
            arousal = [a.kernel.state.arousal for a in members]
            uncertainty = [a.kernel.state.uncertainty for a in members]
            behaviors = Counter(a.behavior for a in members)
            out.append(
                GroupSnapshot(
                    group_id=group.group_id,
                    label=group.label,
                    role=group.role,
                    count=len(members),
                    reach=group.reach,
                    credibility=group.credibility,
                    voice=group.voice,
                    influence=round(sum(a.influence for a in members), 6),
                    belief_mean=round(fmean(beliefs), 6) if beliefs else 0.0,
                    belief_variance=round(pvariance(beliefs), 6) if len(beliefs) > 1 else 0.0,
                    valence_mean=round(fmean(valence), 6) if valence else 0.0,
                    valence_variance=round(pvariance(valence), 6) if len(valence) > 1 else 0.0,
                    arousal_mean=round(fmean(arousal), 6) if arousal else 0.0,
                    arousal_variance=round(pvariance(arousal), 6) if len(arousal) > 1 else 0.0,
                    uncertainty_mean=round(fmean(uncertainty), 6) if uncertainty else 0.0,
                    uncertainty_variance=round(pvariance(uncertainty), 6) if len(uncertainty) > 1 else 0.0,
                    trust_company_mean=round(fmean([a.trust_in_company for a in members]), 6) if members else 0.0,
                    behavior_counts=dict(behaviors),
                )
            )
        return out

    def snapshot(self) -> dict[str, object]:
        records = []
        for record in self.public_records:
            item = asdict(record)
            item["timestamp"] = record.timestamp.isoformat()
            records.append(item)
        return {
            "round": self.round,
            "ts_virtual": self.clock.now().isoformat(),
            "claim_id": self.claim_id,
            "public_channel_closed": self.public_channel_closed,
            "groups": [asdict(group) for group in self.group_snapshots()],
            "agents": [
                {
                    "id": agent.name,
                    "group_id": agent.group_id,
                    "role": agent.role,
                    "reach": agent.reach,
                    "credibility": agent.credibility,
                    "voice": agent.voice,
                    "influence": agent.influence,
                    "belief": round(agent.belief, 6),
                    "behavior": agent.behavior,
                    "privacy_concern": agent.privacy_concern,
                    "trust_in_company": round(agent.trust_in_company, 6),
                    "affect": agent.kernel.state.model_dump(),
                    "micro": {
                        "valence": round(agent.kernel.state.valence, 6),
                        "arousal": round(agent.kernel.state.arousal, 6),
                        "uncertainty": round(agent.kernel.state.uncertainty, 6),
                        "retrieval_priming": round(
                            agent.kernel.last_retrieval.priming_strength
                            if agent.kernel.last_retrieval is not None
                            else 0.0,
                            6,
                        ),
                        "memory_count": agent.kernel.store.count(agent.kernel.agent_id),
                    },
                }
                for agent in self.agents.values()
            ],
            "public_records": records,
            "expressions": [
                {
                    **asdict(record),
                    "timestamp": record.timestamp.isoformat(),
                }
                for record in self.expressions
            ],
            "media_agenda": self.media_agenda,
            "network": {
                "edges": self.network.edge_list(),
                "degrees": {
                    name: len(self.network.neighbors(name)) for name in sorted(self.agents)
                },
            },
            "pending_messages": len(self.pending),
            "pending_public": len(self.public_pending),
            "trace": [asdict(row) for row in self.trace],
        }

    def export_snapshot(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(self.snapshot(), ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )

    def close(self) -> None:
        for agent in self.agents.values():
            agent.kernel.store.close()


def smartwatch_groups() -> list[GroupSpec]:
    """Example Phase-1 panel: A3 B3 C2 D14 E3 = 25 agents."""

    return [
        GroupSpec(
            "A", "初级工程师", count=3, role="engineer",
            reach=0.20, credibility=0.85, voice=0.40,
            privacy_concern=0.45, initial_belief=0.20,
            initial_affect=Affect(valence=-0.1, arousal=0.4, uncertainty=0.4),
            trust={"C": 0.65, "B": 0.45, "D": 0.30, "E": 0.55},
            color="#E05A5A",
        ),
        GroupSpec(
            "B", "科技记者", count=3, role="journalist",
            reach=0.85, credibility=0.55, voice=0.90,
            privacy_concern=0.30, initial_belief=0.25,
            initial_affect=Affect(valence=-0.2, arousal=0.6, uncertainty=0.35),
            trust={"C": 0.35, "A": 0.70, "D": 0.40, "E": 0.60},
            color="#D9A35A",
        ),
        GroupSpec(
            "C", "公关/法务", count=2, role="company",
            reach=0.90, credibility=0.45, voice=0.80,
            privacy_concern=0.40, initial_belief=0.20,
            initial_affect=Affect(valence=-0.3, arousal=0.5, uncertainty=0.5),
            trust={"A": 0.50, "B": 0.30, "D": 0.35, "E": 0.50},
            color="#4A90D9",
        ),
        GroupSpec(
            "D", "重度用户", count=14, role="heavy_user",
            reach=0.10, credibility=0.40, voice=0.30,
            privacy_concern=0.90, initial_belief=0.15,
            initial_behavior="feature_on",
            initial_affect=Affect(valence=-0.4, arousal=0.7, uncertainty=0.65),
            trust={"A": 0.45, "B": 0.55, "C": 0.25, "E": 0.60},
            color="#7A9A5A",
        ),
        GroupSpec(
            "E", "行业分析师", count=3, role="analyst",
            reach=0.40, credibility=0.85, voice=0.50,
            privacy_concern=0.40, initial_belief=0.20,
            initial_affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3),
            trust={"A": 0.65, "B": 0.55, "C": 0.40, "D": 0.55},
            color="#5AAE8A",
        ),
    ]


def smartwatch_outlets() -> list[MediaOutlet]:
    return [
        MediaOutlet("tech_daily", "科技日报", kind="media", reach=0.85, credibility=0.55),
        MediaOutlet("company_blog", "公司公告", kind="company", reach=0.90, credibility=0.35),
        MediaOutlet("independent_lab", "独立安全实验室", kind="independent", reach=0.50, credibility=0.90),
    ]

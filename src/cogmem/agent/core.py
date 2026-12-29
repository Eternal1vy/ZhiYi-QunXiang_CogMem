"""The coupled agent loop.

One ``chat`` call is the unit of coupling:

    perceive -> predict -> prediction error -> SDE event step
    -> mood-congruent retrieval -> memory resonance -> LLM generation
    -> peak-end encoding + schema update -> optional System 2

The three tracks are not called in sequence as independent services.  Retrieval
depends on the current affect and beliefs; the retrieved memories feed back into
the SDE; the resulting affect changes generation temperature and the next
retrieval.  That loop is the object of study.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from ..affect import AffectSDE
from ..clock import Clock, ManualClock, ensure_aware
from ..config import AffectConfig, AppConfig, RetrievalConfig, TraceConfig, load_config
from ..embeddings import Embedder, HashingEmbedder
from ..llm import LLMClient, MockLLM
from ..llm.prompts import generation_messages
from ..memory.peak_end import (
    PeakEndExtractor,
    infer_affect,
    peak_end_index,
    stance_from_text,
)
from ..memory.store import SQLiteStore
from ..memory.trace import consolidate, encode_importance, gamma_for, maybe_sleep, revalue
from ..retrieval import retrieve
from ..schema import BeliefGraph, BeliefUpdater
from ..types import (
    Affect,
    AgentReply,
    EpisodeTurn,
    MemoryItem,
    MemoryKind,
    Personality,
    RetrievalResult,
    SchemaOutcome,
    System2Event,
    new_id,
)
from .scheduler import DualProcessScheduler, System2Decision


def _clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(x)))


def _looks_unfinished(text: str) -> bool:
    markers = ("还没", "没说完", "下次", "回头", "到时候", "？", "?", "等我", "尚未")
    return any(marker in text for marker in markers)


class CognitiveAgent:
    """A single agent whose memory, beliefs and mood co-evolve."""

    def __init__(
        self,
        personality: Personality,
        *,
        store: SQLiteStore | None = None,
        config: AppConfig | None = None,
        embedder: Embedder | None = None,
        llm: LLMClient | None = None,
        clock: Clock | None = None,
        agent_id: str = "agent",
        seed: int | None = None,
        affect_cfg: AffectConfig | None = None,
        retrieval_cfg: RetrievalConfig | None = None,
        trace_cfg: TraceConfig | None = None,
        enable_affect: bool = True,
        enable_schema: bool = True,
        enable_noise: bool = True,
        auto_consolidate: bool = True,
    ) -> None:
        self.config = config or load_config()
        self.personality = personality
        self.agent_id = agent_id
        self.store = store or SQLiteStore(self.config.db_path)
        self.embedder = embedder or HashingEmbedder(self.config.embed_dim)
        self.llm = llm or MockLLM()
        self.clock = clock or ManualClock()
        self.seed = self.config.seed if seed is None else int(seed)

        self.affect_cfg = affect_cfg or self.config.affect
        self.retrieval_cfg = retrieval_cfg or self.config.retrieval
        self.trace_cfg = trace_cfg or self.config.trace
        self.enable_affect = enable_affect
        self.enable_schema = enable_schema
        self.auto_consolidate = auto_consolidate

        self.sde = AffectSDE(self.affect_cfg, seed=self.seed, noise=enable_noise and enable_affect)
        self.state = self._initial_state()
        self.graph = BeliefGraph()
        self.updater = BeliefUpdater(self.config.schema_cfg)
        self.extractor = PeakEndExtractor(self.config.peak_end, self.llm, use_llm=False)
        self.scheduler = DualProcessScheduler(self.config.agent)

        self.turn_index = 0
        self.last_retrieval: RetrievalResult | None = None
        self.last_schema: SchemaOutcome | None = None
        self.last_memory_id: str = ""
        self.system2_events: list[System2Event] = []

    # ------------------------------------------------------------------ state
    def _initial_state(self) -> Affect:
        if not self.enable_affect:
            return Affect(valence=0.0, arousal=0.0, uncertainty=0.3)
        mood = self.personality.mood
        return mood.model_copy(
            update={
                "valence": _clip(mood.valence, -1.0, 1.0),
                "arousal": _clip(mood.arousal, 0.0, 1.0),
                "uncertainty": _clip(mood.uncertainty, 0.0, 1.0),
            }
        )

    def _baseline(self) -> Affect:
        return Affect(
            valence=self.affect_cfg.v_baseline,
            arousal=self.affect_cfg.a_baseline,
            uncertainty=self.affect_cfg.u_baseline,
        )

    def prediction(self) -> Affect:
        """What the agent expects the next event to feel like, before seeing it."""

        base = self._baseline()
        return self.state.blend(base, 0.35)

    def prediction_error(self, observed: Affect, evidence: dict[str, float]) -> tuple[float, float, float]:
        expected = self.prediction()
        pe_affect = (
            abs(observed.valence - expected.valence) / 2.0
            + abs(observed.arousal - expected.arousal)
            + abs(observed.uncertainty - expected.uncertainty)
        ) / 3.0
        pe_schema = 0.0
        if evidence:
            values = self.personality.belief_values()
            pe_schema = sum(
                abs(value - values.get(axis, 0.0)) for axis, value in evidence.items()
            ) / len(evidence)
        pe = 0.65 * pe_affect + 0.35 * pe_schema if evidence else pe_affect
        if observed.valence < 0:
            pe *= 1.10
        return _clip(pe, 0.0, 1.0), _clip(pe_affect, 0.0, 1.0), _clip(pe_schema, 0.0, 1.0)

    # ------------------------------------------------------------------- chat
    def chat(
        self,
        user_text: str,
        *,
        scene: str = "",
        tags: list[str] | None = None,
        observed_affect: Affect | None = None,
        unfinished: bool | None = None,
        now: datetime | None = None,
    ) -> AgentReply:
        if now is not None:
            self.clock.set(now)
        now = ensure_aware(self.clock.now())
        self.turn_index += 1
        pre_affect = self.state

        observed = observed_affect or infer_affect(user_text)
        evidence = stance_from_text(user_text)
        pe, pe_affect, pe_schema = self.prediction_error(observed, evidence)

        # -- fast track: event appraisal enters the SDE -----------------------
        if self.enable_affect:
            appraisal = self.sde.appraisal_from(observed, pe)
            self.state = self.sde.step(
                self.state,
                dt_days=self.affect_cfg.event_dt_days,
                appraisal=appraisal,
            )
        event_affect = self.state

        # -- retrieval under the *current* mood -------------------------------
        query = f"{scene} {user_text}".strip()
        result = self._retrieve(query, scene=scene, now=now)
        self.last_retrieval = result
        recalled = result.weighted_affect
        if self.enable_affect and recalled is not None and result.selected:
            self.state = self.sde.step(
                self.state,
                dt_days=self.affect_cfg.recall_dt_days,
                recall=recalled,
            )
        post_recall_affect = self.state
        temperature = self.sde.temperature(self.state) if self.enable_affect else 0.70

        # -- System 1 generation ---------------------------------------------
        memory_scores = [s.score for s in result.selected]
        system, user = generation_messages(
            personality=self.personality,
            affect=self.state,
            beliefs=self.personality.belief_values(),
            user_text=user_text,
            memories=[s.memory for s in result.selected],
            memory_scores=memory_scores,
            scene=scene,
        )
        text = self.llm.complete(
            system=system,
            user=user,
            temperature=temperature,
            max_tokens=320,
        )

        # -- encode the episode and update the schema -------------------------
        memory = self._encode(
            user_text=user_text,
            reply=text,
            scene=scene,
            tags=tags or [],
            observed=observed,
            evidence=evidence,
            pe=pe,
            unfinished=_looks_unfinished(user_text) if unfinished is None else unfinished,
            result=result,
            now=now,
        )
        self.last_memory_id = memory.id

        schema_outcome = SchemaOutcome()
        if self.enable_schema and evidence:
            self.personality, schema_outcome = self.updater.update(
                self.personality,
                evidence,
                uncertainty=self.state.uncertainty,
                now=now,
                graph=self.graph,
            )
        self.last_schema = schema_outcome

        # Retrieval practice is a real intervention in Track A.  It can be
        # disabled when the experiment supplies an explicit rehearsal dose.
        if self.auto_consolidate:
            self._consolidate_selected(result, now)

        # -- slow track --------------------------------------------------------
        decision = (
            self.scheduler.decide(
                affect=self.state,
                prediction_error=pe,
                fractured=schema_outcome.fractured,
                turn=self.turn_index,
            )
            if (self.enable_affect and self.enable_schema)
            else System2Decision(False)
        )
        system2_event: System2Event | None = None
        if decision.trigger:
            system2_event = self._run_system2(
                result=result,
                reasons=list(decision.reasons),
                now=now,
                schema_outcome=schema_outcome,
            )
            self.scheduler.mark(self.turn_index)

        return AgentReply(
            text=text,
            retrieved_ids=result.ids,
            trace_id=result.trace_id,
            model=getattr(self.llm, "name", "unknown"),
            affect=self.state,
            prediction_error=round(pe, 6),
            temperature=round(temperature, 4),
            system=2 if decision.trigger else 1,
            meta={
                "turn": self.turn_index,
                "memory_id": memory.id,
                "pre_affect": pre_affect.model_dump(),
                "event_affect": event_affect.model_dump(),
                "post_recall_affect": post_recall_affect.model_dump(),
                "post_affect": self.state.model_dump(),
                "pe_affect": round(pe_affect, 6),
                "pe_schema": round(pe_schema, 6),
                "temperature": round(temperature, 4),
                "system2": system2_event.model_dump(mode="json") if system2_event else None,
                "retrieval": self._retrieval_meta(result),
                "schema": schema_outcome.model_dump(mode="json"),
                "unfinished": memory.unfinished,
                "target_memory_id": memory.id,
                "memory_count": self.store.count(self.agent_id),
            },
        )

    # ------------------------------------------------------------- retrieval
    def _retrieve(self, query: str, *, scene: str, now: datetime) -> RetrievalResult:
        memories = self.store.list_memories(self.agent_id)
        result = retrieve(
            memories,
            query=query,
            query_embedding=self.embedder.embed(query),
            affect=self.state,
            beliefs=self.personality.beliefs,
            now=now,
            trace_cfg=self.trace_cfg,
            retrieval_cfg=self.retrieval_cfg,
            scene=scene,
        )
        result.trace_id = new_id("tr")
        return result

    def recall(self, query: str, *, scene: str = "", now: datetime | None = None) -> RetrievalResult:
        """Retrieval-only probe, useful for experiments and unit tests."""

        when = ensure_aware(now or self.clock.now())
        result = self._retrieve(query, scene=scene, now=when)
        self.last_retrieval = result
        return result

    def _consolidate_selected(self, result: RetrievalResult, now: datetime) -> None:
        for scored in result.selected:
            stored = self.store.get(scored.memory.id)
            if stored is None:
                continue
            updated = consolidate(stored, now, self.trace_cfg)
            self.store.upsert(updated)

    @staticmethod
    def _retrieval_meta(result: RetrievalResult) -> dict[str, Any]:
        return {
            "trace_id": result.trace_id,
            "selected": [
                {
                    "id": s.memory.id,
                    "score": s.score,
                    "components": s.components,
                    "affect": s.memory.affect.model_dump(),
                    "unfinished": s.memory.unfinished,
                }
                for s in result.selected
            ],
            "candidates": [
                {
                    "id": s.memory.id,
                    "score": s.score,
                    "components": s.components,
                }
                for s in result.candidates
            ],
        }

    # --------------------------------------------------------------- encoding
    def _encode(
        self,
        *,
        user_text: str,
        reply: str,
        scene: str,
        tags: list[str],
        observed: Affect,
        evidence: dict[str, float],
        pe: float,
        unfinished: bool,
        result: RetrievalResult,
        now: datetime,
    ) -> MemoryItem:
        turns = [
            EpisodeTurn(role="user", content=user_text, affect=observed),
            EpisodeTurn(role="assistant", content=reply, affect=self.state),
        ]
        card = self.extractor.extract(turns, self.personality, scene=scene)
        p_index = peak_end_index(card, self.config.peak_end)
        importance = encode_importance(
            pe,
            observed.arousal,
            observed.valence,
            self.trace_cfg,
            peak_end_index=p_index,
        )
        content = f"{scene}｜{user_text}" if scene else user_text
        memory = MemoryItem(
            agent_id=self.agent_id,
            kind=MemoryKind.EPISODE,
            content=content,
            assistant_reply=reply,
            created_at=now,
            last_accessed_at=now,
            importance=importance,
            gamma=gamma_for(observed.valence, observed.arousal, self.trace_cfg),
            t0_days=self.trace_cfg.t0_days,
            unfinished=unfinished,
            scene=scene,
            tags=list(dict.fromkeys([*(tags or []), *card.tags]))[:10],
            affect=observed.blend(self.state, 0.5),
            stance=evidence,
            source_ids=result.ids,
            meta={
                "reply": reply,
                "prediction_error": round(pe, 6),
                "peak_end_index": round(p_index, 6),
                "card": card.model_dump(mode="json"),
                "event_affect": observed.model_dump(),
            },
            embedding=self.embedder.embed(content).tolist(),
        )
        self.store.upsert(memory)
        return memory

    # --------------------------------------------------------------- system 2
    def _run_system2(
        self,
        *,
        result: RetrievalResult,
        reasons: list[str],
        now: datetime,
        schema_outcome: SchemaOutcome,
    ) -> System2Event:
        before = self.state
        revalued: list[str] = []
        selected = result.selected[:4]
        for scored in selected:
            stored = self.store.get(scored.memory.id)
            if stored is None:
                continue
            gain = self.config.agent.revaluation_gain * (0.5 + 0.5 * abs(stored.affect.valence))
            updated = revalue(stored, now, self.trace_cfg, gain=gain)
            self.store.upsert(updated)
            revalued.append(updated.id)

        # Aggregate evidence from what was recalled, weighted by trace strength.
        evidence_items: list[tuple[dict[str, float], float]] = []
        for scored in result.selected:
            stored = self.store.get(scored.memory.id)
            if stored and stored.stance:
                evidence_items.append((stored.stance, max(0.05, scored.components["trace"])))
        aggregate = self.updater.aggregate_evidence(self.personality, evidence_items)
        extra_updates = 0
        if self.enable_schema and aggregate:
            self.personality, extra = self.updater.update(
                self.personality,
                aggregate,
                uncertainty=min(1.0, self.state.uncertainty + 0.1),
                now=now,
                graph=self.graph,
            )
            extra_updates = len(extra.updates)
            schema_outcome = extra
            self.last_schema = extra

        reflection = self._reflection_text(result, reasons)
        reflection_memory = MemoryItem(
            agent_id=self.agent_id,
            kind=MemoryKind.REFLECTION,
            content=reflection,
            created_at=now,
            last_accessed_at=now,
            importance=0.72,
            gamma=gamma_for(-0.2, 0.5, self.trace_cfg),
            t0_days=self.trace_cfg.t0_days,
            scene=result.selected[0].memory.scene if result.selected else "",
            tags=["反思", "system2"],
            affect=Affect(
                valence=self.state.valence,
                arousal=max(0.25, self.state.arousal * 0.92),
                uncertainty=max(0.15, self.state.uncertainty * 0.78),
            ),
            source_ids=result.ids,
            meta={"reasons": reasons},
            embedding=self.embedder.embed(reflection).tolist(),
        )
        self.store.upsert(reflection_memory)

        # Reflection is a down-regulation attempt; it is not guaranteed to work.
        if self.enable_affect:
            target = Affect(
                valence=self.state.valence * 0.95,
                arousal=max(0.20, self.state.arousal * 0.92),
                uncertainty=max(0.15, self.state.uncertainty * 0.78),
            )
            self.state = self.sde.step(
                self.state,
                dt_days=self.config.agent.system2_revaluation_days,
                appraisal=target,
            )

        event = System2Event(
            turn=self.turn_index,
            reasons=reasons,
            revalued_ids=revalued,
            belief_updates=len(schema_outcome.updates) + extra_updates,
            reflection_id=reflection_memory.id,
            affect_before=before,
            affect_after=self.state,
            meta={
                "reflection": reflection,
                "aggregate_evidence": aggregate,
                "topology": self.graph.topology(),
            },
        )
        self.system2_events.append(event)
        return event

    def _reflection_text(self, result: RetrievalResult, reasons: list[str]) -> str:
        if result.selected:
            anchor = result.selected[0].memory.content[:60]
            return (
                f"我发现自己又回到「{anchor}」这件事上。"
                f"触发它的不是事实本身，而是我现在的不确定（{', '.join(reasons)}）。"
                "也许我需要把“当时发生了什么”和“我现在相信什么”分开来看。"
            )
        return (
            "我现在没有找到具体的记忆，但身体还处于警觉里。"
            "先不急着下结论，等这阵感觉过去再判断。"
        )

    # ------------------------------------------------------------ maintenance
    def tick(
        self,
        *,
        days: float = 1.0,
        steps: int = 1,
        now: datetime | None = None,
    ) -> None:
        """Advance time without retrieval or encoding.

        Used by the sparse-retention manipulation: mundane days should let a
        trace decay rather than re-activate it.
        """

        for _ in range(max(1, steps)):
            if now is not None:
                self.clock.set(now)
            else:
                self.clock.advance(days=days)
            if self.enable_affect:
                self.state = self.sde.step(
                    self.state, dt_days=self.affect_cfg.tick_dt_days, noise=True
                )
            now = ensure_aware(self.clock.now())
            for memory in self.store.list_memories(self.agent_id):
                updated = maybe_sleep(memory, now, self.trace_cfg)
                if updated.state != memory.state or updated.low_weight_streak != memory.low_weight_streak:
                    self.store.upsert(updated)

    def summary(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "turns": self.turn_index,
            "affect": self.state.model_dump(),
            "beliefs": {axis: b.model_dump(mode="json") for axis, b in self.personality.beliefs.items()},
            "memory_count": self.store.count(self.agent_id),
            "system2_events": [e.model_dump(mode="json") for e in self.system2_events],
            "topology": self.graph.topology(),
        }

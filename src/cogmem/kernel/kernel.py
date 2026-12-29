"""Minimal independent kernel loop with three extension points.

This is intentionally not a subclass of ``CognitiveAgent``.  It owns the fixed
loop and composes small components; plugins may read ``TurnContext`` and return
typed patches/deltas.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import datetime
from typing import Any, Sequence

from ..affect import AffectSDE
from ..agent.scheduler import DualProcessScheduler
from ..clock import ManualClock, ensure_aware
from ..config import AppConfig
from ..core.config import CoreConfig
from ..core.experiment import ExperimentConfig
from ..core.contracts import CoreComponents
from ..core.snapshot import build_snapshot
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
from ..memory.trace import consolidate, encode_importance, gamma_for, revalue
from ..retrieval import RecallPolicy, apply_recall_policy, retrieve
from ..schema import BeliefGraph, BeliefUpdater
from ..types import (
    Affect,
    AgentReply,
    BeliefUpdate,
    EpisodeTurn,
    MemoryItem,
    MemoryKind,
    Personality,
    RetrievalResult,
    SchemaOutcome,
    System2Event,
    new_id,
)
from .plugins import PluginRegistry
from .types import (
    CompositeHooks,
    EpisodeContext,
    HookBinding,
    MemoryPatch,
    StateDelta,
    TurnContext,
    TurnHooks,
)


def _clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(x)))


def _looks_unfinished(text: str) -> bool:
    markers = ("还没", "没说完", "下次", "回头", "到时候", "？", "?", "等我", "尚未")
    return any(marker in text for marker in markers)


class Kernel:
    """Minimal fixed loop: PE -> appraisal -> Z -> R -> Z -> G -> encode -> B."""

    def __init__(
        self,
        personality: Personality,
        *,
        core_config: CoreConfig | None = None,
        components: CoreComponents | None = None,
        hooks: Sequence[TurnHooks] | None = None,
        plugin_registry: PluginRegistry | None = None,
        app_config: AppConfig | None = None,
        enable_system2: bool = False,
        index_assistant: bool = False,
        session_id: str | None = None,
        experiment: ExperimentConfig | None = None,
        recall_policy: RecallPolicy | None = None,
        store: SQLiteStore | None = None,
        embedder: Embedder | None = None,
        llm: LLMClient | None = None,
        clock=None,
        agent_id: str = "kernel",
        seed: int = 7,
        auto_consolidate: bool = True,
    ) -> None:
        self.core_config = core_config or CoreConfig()
        self.experiment = experiment or ExperimentConfig()
        self.config = app_config or self.core_config.to_app_config()
        if app_config is None:
            self.config = self.config.model_copy(
                update={
                    "retrieval": self.config.retrieval.model_copy(
                        update={
                            "context_affect_weight": self.experiment.context_affect_weight,
                            "context_scene_weight": self.experiment.context_scene_weight,
                        }
                    ),
                    "schema_cfg": self.config.schema_cfg.model_copy(
                        update={"z_to_b_weight": self.experiment.z_to_b_weight}
                    ),
                }
            )
        self.config_hash = (
            self.core_config.resolved_config_hash()
            if app_config is None
            else hashlib.sha256(
                json.dumps(
                    self.config.model_dump(mode="json"),
                    sort_keys=True,
                    ensure_ascii=False,
                ).encode("utf-8")
            ).hexdigest()
        )
        self.personality = personality
        self.agent_id = agent_id
        self.store = store or SQLiteStore(self.config.db_path)
        self.embedder = embedder or HashingEmbedder(self.config.embed_dim)
        self.llm = llm or MockLLM()
        self.clock = clock or ManualClock()
        self.seed = int(seed)
        self.auto_consolidate = auto_consolidate
        self.components = components or CoreComponents()
        bindings: list[tuple[int, str, TurnHooks]] = []
        for i, item in enumerate(hooks or ()):
            if isinstance(item, HookBinding):
                bindings.append((item.priority, item.name, item.plugin))
            else:
                bindings.append((100, f"anonymous-{i}", item))
        if plugin_registry is not None:
            for name, plugin in plugin_registry.bindings():
                bindings.append((100, name, plugin))
        bindings.sort(key=lambda item: (item[0], item[1]))
        self.hooks = CompositeHooks(
            tuple(item[2] for item in bindings),
            names=[item[1] for item in bindings],
        )
        self.plugin_registry = plugin_registry
        self.session_id = session_id
        self.plugin_state: dict[str, Any] = {}
        self.plugin_schema_versions = (
            plugin_registry.schema_versions() if plugin_registry is not None else {}
        )
        self.plugin_audit: list[dict[str, Any]] = []
        self.plugin_errors: list[str] = []
        self.episode_id = ""
        self.episode_turns: list[str] = []
        self.episode_memory_ids: list[str] = []
        self.episode_affect: list[dict[str, float]] = []
        self.enable_system2 = enable_system2
        self.index_assistant = index_assistant
        self.recall_policy = recall_policy
        self.last_recall_meta: dict[str, Any] = {}
        self.scheduler = DualProcessScheduler(self.config.agent)
        self.system2_events: list[System2Event] = []

        self.affect_cfg = self.config.affect
        self.retrieval_cfg = self.config.retrieval
        self.trace_cfg = self.config.trace
        self.sde = self.components.affect or AffectSDE(
            self.affect_cfg, seed=self.seed, noise=True
        )
        self.state = self.personality.mood.model_copy(
            update={
                "valence": _clip(self.personality.mood.valence, -1.0, 1.0),
                "arousal": _clip(self.personality.mood.arousal, 0.0, 1.0),
                "uncertainty": _clip(self.personality.mood.uncertainty, 0.0, 1.0),
            }
        )
        self.graph = BeliefGraph()
        self.updater = self.components.belief or BeliefUpdater(self.config.schema_cfg)
        self.extractor = PeakEndExtractor(
            self.config.peak_end, self.llm, use_llm=False
        )
        self.turn_index = 0
        self.last_retrieval: RetrievalResult | None = None
        self.last_schema: SchemaOutcome | None = None
        self.last_memory_id = ""

    # ---------------------------------------------------------------- helpers
    def _baseline(self) -> Affect:
        return Affect(
            valence=self.affect_cfg.v_baseline,
            arousal=self.affect_cfg.a_baseline,
            uncertainty=self.affect_cfg.u_baseline,
        )

    def prediction(self) -> Affect:
        return self.state.blend(self._baseline(), 0.35)

    def prediction_error(
        self, observed: Affect, evidence: dict[str, float]
    ) -> tuple[float, float, float]:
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
        bz = self.experiment.b_to_z_weight
        pe = (1.0 - bz) * pe_affect + bz * pe_schema if evidence else pe_affect
        if observed.valence < 0:
            pe *= 1.10
        return _clip(pe, 0.0, 1.0), _clip(pe_affect, 0.0, 1.0), _clip(
            pe_schema, 0.0, 1.0
        )

    def _retrieve(
        self,
        query: str,
        *,
        scene: str,
        now: datetime,
        include_invalid: bool = False,
        as_of: datetime | None = None,
    ) -> RetrievalResult:
        if self.components.retriever is None:
            result = retrieve(
                self.store.list_memories(self.agent_id),
                query=query,
                query_embedding=self.embedder.embed(query),
                affect=self.state,
                beliefs=self.personality.beliefs,
                now=now,
                trace_cfg=self.trace_cfg,
                retrieval_cfg=self.retrieval_cfg,
                scene=scene,
                include_invalid=include_invalid,
                as_of=as_of,
            )
        else:
            result = self.components.retriever(
                self.store.list_memories(self.agent_id),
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

    def recall(
        self,
        query: str,
        *,
        scene: str = "",
        now: datetime | None = None,
        include_invalid: bool = False,
        as_of: datetime | None = None,
    ) -> RetrievalResult:
        when = ensure_aware(now or self.clock.now())
        result = self._retrieve(
            query,
            scene=scene,
            now=when,
            include_invalid=include_invalid,
            as_of=as_of,
        )
        if self.recall_policy is not None:
            result, self.last_recall_meta = apply_recall_policy(result, self.recall_policy)
        self.last_retrieval = result
        return result

    def _encode(self, **kwargs: Any) -> MemoryItem:
        if self.components.encoder is not None:
            return self.components.encoder.encode(**kwargs)

        user_text = kwargs["user_text"]
        reply = kwargs["reply"]
        scene = kwargs["scene"]
        tags = kwargs["tags"]
        observed = kwargs["observed"]
        evidence = kwargs["evidence"]
        pe = kwargs["pe"]
        unfinished = kwargs["unfinished"]
        result = kwargs["result"]
        now = kwargs["now"]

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
            embedding=self.embedder.embed(
                f"{content}\n助手：{reply}" if self.index_assistant else content
            ).tolist(),
        )
        return memory

    def _consolidate_selected(self, result: RetrievalResult, now: datetime) -> None:
        for scored in result.selected:
            stored = self.store.get(scored.memory.id)
            if stored is None:
                continue
            self.store.upsert(consolidate(stored, now, self.trace_cfg))

    def _apply_delta(self, delta: StateDelta, *, stage: str = "post_turn") -> None:
        if delta.affect is not None:
            a = delta.affect
            self.state = Affect(
                valence=_clip(a.valence, -1.0, 1.0),
                arousal=_clip(a.arousal, 0.0, 1.0),
                uncertainty=_clip(a.uncertainty, 0.0, 1.0),
            )
        if delta.beliefs:
            beliefs = {
                axis: b.model_copy(deep=True)
                for axis, b in self.personality.beliefs.items()
            }
            for axis, value in delta.beliefs.items():
                if axis not in beliefs:
                    continue
                beliefs[axis] = beliefs[axis].model_copy(
                    update={"value": _clip(value, -1.0, 1.0)}
                )
            self.personality = self.personality.model_copy(
                update={"beliefs": beliefs}
            )
        patch_counts: dict[str, int] = {}
        for patch in delta.memory_patch:
            patch_counts[patch.memory_id] = patch_counts.get(patch.memory_id, 0) + 1
        conflict_ids = set()
        for memory_id, count in patch_counts.items():
            if count > 1:
                conflict_ids.add(memory_id)
                self.plugin_audit.append(
                    {
                        "stage": stage,
                        "memory_id": memory_id,
                        "conflict": True,
                        "patch_count": count,
                        "applied": False,
                    }
                )
        for patch in delta.memory_patch:
            if patch.memory_id in conflict_ids:
                continue
            self._apply_memory_patch(patch, stage=stage)
        for memory in delta.memory_append:
            self.store.upsert(memory)
        if delta.plugin_state:
            self.plugin_state.update(delta.plugin_state)

    def _patch_memory_object(
        self, memory: MemoryItem, patch: MemoryPatch, *, stage: str
    ) -> MemoryItem:
        if patch.memory_id != memory.id:
            self.plugin_audit.append(
                {"stage": stage, "plugin_name": patch.source_plugin or "anonymous", "memory_id": patch.memory_id, "reason": patch.reason, "applied": False, "why": "id_mismatch"}
            )
            return memory
        old_adj = memory.importance_adjustment
        new_adj = _clip(old_adj + float(patch.importance_delta), -1.0, 1.0)
        updated = memory.model_copy(
            update={
                "importance_adjustment": new_adj,
                "affect": patch.affect if patch.affect is not None else memory.affect,
                "tags": list(dict.fromkeys([*memory.tags, *patch.tags])),
            }
        )
        self.plugin_audit.append(
            {
                "stage": stage,
                "plugin_name": patch.source_plugin or "anonymous",
                "memory_id": memory.id,
                "reason": patch.reason,
                "applied": True,
                "old_adjustment": round(old_adj, 6),
                "new_adjustment": round(new_adj, 6),
            }
        )
        return updated

    def _apply_memory_patch(self, patch: MemoryPatch, *, stage: str) -> None:
        stored = self.store.get(patch.memory_id)
        if stored is None:
            self.plugin_audit.append(
                {"stage": stage, "memory_id": patch.memory_id, "reason": patch.reason, "applied": False, "why": "missing"}
            )
            return
        if self.episode_id and patch.memory_id not in self.episode_memory_ids:
            self.plugin_audit.append(
                {"stage": stage, "memory_id": patch.memory_id, "reason": patch.reason, "applied": False, "why": "out_of_episode"}
            )
            return
        updated = self._patch_memory_object(stored, patch, stage=stage)
        self.store.upsert(updated)

    # ------------------------------------------------------------- system 2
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

    def _boost_confidence_from_recall(
        self, result: RetrievalResult
    ) -> tuple[Personality, SchemaOutcome]:
        """R->B as confidence modulation, not another stance update.

        The main path has already assimilated the event stance, so a second
        stance update is often swallowed by alpha.  This path follows
        "the more I recall it, the more confident I become":
            p' = clip(p + eta_p * align(recalled_stance, b), .05, 1)
        """

        gain = self.config.agent.r_to_b_confidence_gain
        beliefs = {axis: b.model_copy(deep=True) for axis, b in self.personality.beliefs.items()}
        updates: list[BeliefUpdate] = []
        for axis, belief in beliefs.items():
            weighted: list[tuple[float, float]] = []
            for scored in result.selected:
                stored = self.store.get(scored.memory.id)
                if stored is None or axis not in stored.stance:
                    continue
                weight = max(0.05, float(scored.components.get("trace", 0.05)))
                weighted.append((float(stored.stance[axis]), weight))
            if not weighted:
                continue
            denom = sum(w for _, w in weighted)
            evidence = sum(v * w for v, w in weighted) / denom
            alignment = _clip(evidence * belief.value, -1.0, 1.0)
            before = belief.value
            before_p = belief.confidence
            after_p = _clip(before_p + gain * alignment, 0.05, 1.0)
            if abs(after_p - before_p) < 1e-9:
                continue
            beliefs[axis] = belief.model_copy(update={"confidence": after_p})
            updates.append(
                BeliefUpdate(
                    axis=axis,
                    before=before,
                    evidence=round(evidence, 4),
                    after=before,
                    confidence_before=round(before_p, 4),
                    confidence_after=round(after_p, 4),
                    dissonance=round(abs(alignment), 4),
                    alpha=round(gain, 4),
                    threshold=0.0,
                    mode="assimilate",
                )
            )
        outcome = SchemaOutcome(
            updates=updates,
            max_dissonance=max((u.dissonance for u in updates), default=0.0),
            max_alpha=gain,
            fractured=False,
            meta={"r_to_b": "confidence", "gain": gain},
        )
        return self.personality.model_copy(update={"beliefs": beliefs}), outcome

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
        for scored in result.selected[:4]:
            stored = self.store.get(scored.memory.id)
            if stored is None:
                continue
            gain = self.config.agent.revaluation_gain * (
                0.5 + 0.5 * abs(stored.affect.valence)
            )
            updated = revalue(stored, now, self.trace_cfg, gain=gain)
            self.store.upsert(updated)
            revalued.append(updated.id)

        evidence_items: list[tuple[dict[str, float], float]] = []
        for scored in result.selected:
            stored = self.store.get(scored.memory.id)
            if stored and stored.stance:
                evidence_items.append(
                    (stored.stance, max(0.05, scored.components["trace"]))
                )
        aggregate = self.updater.aggregate_evidence(self.personality, evidence_items)
        extra_updates = 0
        gain_p = self.config.agent.r_to_b_confidence_gain
        if gain_p > 0:
            self.personality, extra = self._boost_confidence_from_recall(result)
            extra_updates = len(extra.updates)
            schema_outcome = extra
            self.last_schema = extra
            self.last_system2_schema = extra
        elif aggregate:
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
            self.last_system2_schema = extra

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

    def tick(self, *, days: float = 1.0, steps: int = 1, now: datetime | None = None) -> None:
        from ..memory.trace import maybe_sleep

        for _ in range(max(1, steps)):
            if now is not None:
                self.clock.set(now)
            else:
                self.clock.advance(days=days)
            self.state = self.sde.step(
                self.state, dt_days=self.affect_cfg.tick_dt_days, noise=True
            )
            when = ensure_aware(self.clock.now())
            for memory in self.store.list_memories(self.agent_id):
                updated = maybe_sleep(memory, when, self.trace_cfg)
                if (
                    updated.state is not memory.state
                    or updated.low_weight_streak != memory.low_weight_streak
                ):
                    self.store.upsert(updated)

    # --------------------------------------------------------------- episodes
    def start_episode(
        self, episode_id: str | None = None, session_id: str | None = None
    ) -> str:
        self.episode_id = episode_id or new_id("ep")
        self.session_id = session_id
        self.episode_turns = []
        self.episode_memory_ids = []
        self.episode_affect = []
        self.plugin_errors = []
        return self.episode_id

    def end_episode(self) -> StateDelta | None:
        ctx = EpisodeContext(
            episode_id=self.episode_id,
            turns=tuple(self.episode_turns),
            memory_ids=tuple(self.episode_memory_ids),
            memories=tuple(
                m.model_dump(mode="json")
                for m in self.store.list_memories(self.agent_id)
                if m.id in set(self.episode_memory_ids)
            ),
            affect_trajectory=tuple(self.episode_affect),
        )
        delta = self.hooks.post_episode(ctx)
        self.plugin_errors = list(self.hooks.errors)
        if delta is not None:
            self._apply_delta(delta, stage="post_episode")
        self.episode_id = ""
        return delta

    # ------------------------------------------------------------------- step
    def step(
        self,
        event: str,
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
        if not self.episode_id:
            self.start_episode()
        pre_affect = self.state

        observed = observed_affect or infer_affect(event)
        evidence = stance_from_text(event)
        pe, pe_affect, pe_schema = self.prediction_error(observed, evidence)

        ctx = TurnContext(
            turn=self.turn_index,
            now=now,
            event=event,
            scene=scene,
            observed=observed,
            evidence=evidence,
            pe=pe,
            pre_affect=pre_affect,
            state=self.state,
            plugin_state=dict(self.plugin_state),
        )
        patch = self.hooks.pre_appraisal(ctx)
        appraisal = (
            patch.appraisal
            if patch is not None and patch.appraisal is not None
            else self.sde.appraisal_from(observed, pe)
        )
        self.state = self.sde.step(
            self.state,
            dt_days=self.affect_cfg.event_dt_days,
            appraisal=appraisal,
        )

        query = f"{scene} {event}".strip()
        result = self._retrieve(query, scene=scene, now=now)
        if self.recall_policy is not None:
            result, self.last_recall_meta = apply_recall_policy(result, self.recall_policy)
        ctx = replace(ctx, state=self.state, result=result)
        result = self.hooks.post_retrieval(ctx, result)
        self.last_retrieval = result

        recalled = result.weighted_affect
        if recalled is not None and result.selected:
            self.state = self.sde.step(
                self.state,
                dt_days=self.affect_cfg.recall_dt_days,
                recall=recalled,
            )
        ctx = replace(ctx, state=self.state, result=result)
        temperature = self.sde.temperature(self.state)

        memory_scores = [s.score for s in result.selected]
        system, user = generation_messages(
            personality=self.personality,
            affect=self.state,
            beliefs=self.personality.belief_values(),
            user_text=event,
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

        memory = self._encode(
            user_text=event,
            reply=text,
            scene=scene,
            tags=tags or [],
            observed=observed,
            evidence=evidence,
            pe=pe,
            unfinished=_looks_unfinished(event) if unfinished is None else unfinished,
            result=result,
            now=now,
        )
        if memory.id not in self.episode_memory_ids:
            self.episode_memory_ids.append(memory.id)
        memory = memory.model_copy(
            update={
                "session_id": memory.session_id or self.session_id,
                "episode_id": memory.episode_id or self.episode_id,
                "recorded_at": memory.recorded_at or now,
                "source_role": memory.source_role or "user",
            }
        )
        pre_patch = self.hooks.pre_encode(ctx, memory)
        if pre_patch is not None:
            memory = self._patch_memory_object(memory, pre_patch, stage="pre_encode")
        self.store.upsert(memory)
        self.last_memory_id = memory.id
        self.last_retrieval = result

        ctx = replace(ctx, state=self.state, result=result, memory=memory, reply=text)
        schema_outcome = SchemaOutcome()
        if evidence:
            belief_patch = self.hooks.pre_belief(ctx)
            belief_u = (
                belief_patch.uncertainty
                if belief_patch is not None and belief_patch.uncertainty is not None
                else self.state.uncertainty
            )
            self.personality, schema_outcome = self.updater.update(
                self.personality,
                evidence,
                uncertainty=belief_u,
                now=now,
                graph=self.graph,
            )
        self.last_schema = schema_outcome

        if self.auto_consolidate:
            self._consolidate_selected(result, now)

        system2_event = None
        self.last_main_schema = schema_outcome
        if self.enable_system2:
            decision = self.scheduler.decide(
                affect=self.state,
                prediction_error=pe,
                fractured=schema_outcome.fractured,
                turn=self.turn_index,
            )
            if decision.trigger:
                system2_event = self._run_system2(
                    result=result,
                    reasons=list(decision.reasons),
                    now=now,
                    schema_outcome=schema_outcome,
                )
                self.scheduler.mark(self.turn_index)
                schema_outcome = self.last_schema or schema_outcome

        ctx = replace(
            ctx,
            state=self.state,
            result=result,
            memory=memory,
            reply=text,
            schema_outcome=schema_outcome,
        )
        delta = self.hooks.post_turn(ctx)
        if delta is not None:
            self._apply_delta(delta)
        self.episode_turns.append(event)
        self.episode_affect.append(self.state.model_dump())
        self.plugin_errors = list(self.hooks.errors)

        return AgentReply(
            text=text,
            retrieved_ids=result.ids,
            trace_id=result.trace_id,
            model=getattr(self.llm, "name", "unknown"),
            affect=self.state,
            prediction_error=round(pe, 6),
            temperature=round(temperature, 4),
            system=2 if system2_event is not None else 1,
            meta={
                "memory_id": memory.id,
                "system2": system2_event.model_dump(mode="json") if system2_event else None,
                "pe_affect": round(pe_affect, 6),
                "pe_schema": round(pe_schema, 6),
                "schema_outcome": schema_outcome.model_dump(mode="json"),
                "plugin_state": dict(self.plugin_state),
            },
        )

    def snapshot(self) -> dict[str, Any]:
        return build_snapshot(self)

    def export_state(self) -> dict[str, Any]:
        """Full state needed for restore/replay (unlike read-only snapshot)."""

        rng = getattr(self.sde, "rng", None)
        return {
            "config_hash": self.config_hash,
            "turn": self.turn_index,
            "clock": self.clock.now().isoformat(),
            "affect": self.state.model_dump(mode="json"),
            "personality": self.personality.model_dump(mode="json"),
            "plugin_state": dict(self.plugin_state),
            "plugin_schema_versions": dict(self.plugin_schema_versions),
            "plugin_audit": list(self.plugin_audit),
            "memories": [
                m.model_dump(mode="json")
                for m in self.store.list_memories(self.agent_id)
            ],
            "graph_edges": self.graph.edge_list(),
            "rng_state": rng.bit_generator.state if rng is not None else None,
        }

    def persist_snapshot(self, snapshot_id: str | None = None) -> str:
        """Write a full state + read-only snapshot into the SQLite snapshots table."""

        snap = build_snapshot(self)
        sid = snapshot_id or new_id("snap")
        self.store.save_snapshot(
            snapshot_id=sid,
            agent_id=self.agent_id,
            ts_virtual=self.clock.now(),
            session_state_hash=snap["session_state_hash"],
            payload=self.export_state(),
        )
        return sid

    def restore_snapshot(self, snapshot_id: str) -> None:
        row = self.store.get_snapshot(snapshot_id)
        if row is None:
            raise KeyError(f"snapshot not found: {snapshot_id}")
        self.restore_state(row["payload"])
        actual = build_snapshot(self)["session_state_hash"]
        if actual != row["session_state_hash"]:
            raise ValueError("snapshot hash mismatch after restore")

    def restore_state(self, state: dict[str, Any]) -> None:
        """Restore a previously exported state; refuses config mismatch."""

        if state.get("config_hash") != self.config_hash:
            raise ValueError("config hash mismatch; refusing restore")
        if state.get("plugin_schema_versions", {}) != self.plugin_schema_versions:
            raise ValueError("plugin schema version mismatch; refusing restore")
        self.state = Affect.model_validate(state["affect"])
        self.personality = Personality.model_validate(state["personality"])
        self.plugin_state = dict(state.get("plugin_state", {}))
        self.plugin_audit = list(state.get("plugin_audit", []))
        self.turn_index = int(state["turn"])
        self.clock.set(datetime.fromisoformat(state["clock"]))
        self.store.delete_agent(self.agent_id)
        for raw in state.get("memories", []):
            memory = MemoryItem.model_validate(raw).model_copy(
                update={"agent_id": self.agent_id}
            )
            self.store.upsert(memory)
        edges = state.get("graph_edges", [])
        self.graph = BeliefGraph(edges if edges else None)
        rng_state = state.get("rng_state")
        rng = getattr(self.sde, "rng", None)
        if rng is not None and rng_state is not None:
            rng.bit_generator.state = rng_state

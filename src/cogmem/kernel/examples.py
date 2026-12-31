"""Reference extensions: PeakEndEncoder (component) and RuminationPlugin (hook).

These are deliberately small prototypes used to stress-test the extension
points, not final psychological models.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from ..config import PeakEndConfig, TraceConfig
from ..embeddings import Embedder
from ..llm import LLMClient, MockLLM
from ..memory.peak_end import (
    PeakEndExtractor,
    peak_end_index,
)
from ..memory.trace import encode_importance, gamma_for
from ..types import (
    Affect,
    EpisodeTurn,
    MemoryItem,
    MemoryKind,
    Personality,
    RetrievalResult,
)
from .types import AppraisalPatch, EpisodeContext, MemoryPatch, StateDelta, TurnContext


class PeakEndEncoder:
    """Component-level extension: replace encoding, keep the fixed loop."""

    def __init__(
        self,
        *,
        personality: Personality,
        embedder: Embedder,
        trace_cfg: TraceConfig,
        peak_cfg: PeakEndConfig | None = None,
        llm: LLMClient | None = None,
        agent_id: str = "peak-end",
    ) -> None:
        self.agent_id = agent_id
        self.personality = personality
        self.embedder = embedder
        self.trace_cfg = trace_cfg
        self.peak_cfg = peak_cfg or PeakEndConfig()
        self.extractor = PeakEndExtractor(
            self.peak_cfg, llm or MockLLM(), use_llm=False
        )

    def encode(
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
            EpisodeTurn(role="assistant", content=reply, affect=observed),
        ]
        card = self.extractor.extract(turns, self.personality, scene=scene)
        p_index = peak_end_index(card, self.peak_cfg)
        importance = encode_importance(
            pe,
            observed.arousal,
            observed.valence,
            self.trace_cfg,
            peak_end_index=p_index,
        )
        content = f"{scene}｜{user_text}" if scene else user_text
        return MemoryItem(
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
            affect=observed.blend(observed, 0.5),
            stance=evidence,
            source_ids=result.ids,
            meta={
                "reply": reply,
                "prediction_error": round(pe, 6),
                "peak_end_index": round(p_index, 6),
                "card": card.model_dump(mode="json"),
                "encoder": "peak_end",
            },
            embedding=self.embedder.embed(content).tolist(),
        )


class RuminationPlugin:
    """Hook-level extension: post_retrieval + post_turn."""

    def __init__(self, *, threshold: float = 0.4) -> None:
        self.threshold = threshold

    def pre_appraisal(self, ctx: TurnContext) -> AppraisalPatch | None:
        return None

    def post_retrieval(
        self, ctx: TurnContext, result: RetrievalResult
    ) -> RetrievalResult:
        state = ctx.plugin_state.get("rumination", {})
        count = int(state.get("count", 0))
        if count > 0 and result.candidates:
            result.selected = sorted(
                result.candidates,
                key=lambda s: (
                    s.memory.affect.valence < 0,
                    s.memory.importance,
                    s.score,
                ),
                reverse=True,
            )[: min(3, len(result.candidates))]
        return result

    def pre_belief(self, ctx: TurnContext):
        return None

    def post_turn(self, ctx: TurnContext) -> StateDelta | None:
        state = ctx.plugin_state.get("rumination", {})
        count = int(state.get("count", 0))
        if ctx.state.valence < -self.threshold:
            return StateDelta(
                plugin_state={"rumination": {"count": count + 1}},
                affect=Affect(
                    valence=ctx.state.valence,
                    arousal=min(1.0, ctx.state.arousal + 0.02),
                    uncertainty=min(1.0, ctx.state.uncertainty + 0.01),
                ),
            )
        return StateDelta(plugin_state={"rumination": {"count": count}})


class PeakEndPlugin:
    """Episode-level extension: review peak/end memories at episode end."""

    def pre_appraisal(self, ctx: TurnContext) -> AppraisalPatch | None:
        return None

    def pre_encode(self, ctx: TurnContext, memory: MemoryItem) -> MemoryPatch | None:
        return None

    def post_retrieval(self, ctx: TurnContext, result: RetrievalResult) -> RetrievalResult:
        return result

    def pre_belief(self, ctx: TurnContext):
        return None

    def post_turn(self, ctx: TurnContext) -> StateDelta | None:
        return None

    def post_episode(self, ctx: EpisodeContext) -> StateDelta | None:
        if not ctx.memories:
            return None
        peak = max(
            ctx.memories,
            key=lambda m: abs(float(m.get("affect", {}).get("valence", 0.0))),
        )
        end = ctx.memories[-1]
        patches = []
        for item, delta in ((peak, 0.10), (end, 0.05)):
            patches.append(
                MemoryPatch(
                    memory_id=str(item["id"]),
                    importance_delta=delta,
                    reason="peak_end",
                )
            )
        return StateDelta(memory_patch=tuple(patches), plugin_state={"peak_end": {"patched": len(patches)}})

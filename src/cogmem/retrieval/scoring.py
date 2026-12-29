"""The unified retrieval score.

    score(m_j) = cos(q, e_j)
                 + lambda_1 * s_j(t)          # trace / peak-end / forgetting
                 + lambda_2 * sim(z_t, c_j)   # mood + scene congruence
                 + lambda_3 * <e_j, b_t>      # confirmation bias
                 + lambda_4 * 1[unfinished]   # Zeigarnik effect

The implementation keeps every term as a named component in the result, so an
ablation can remove one term without changing anything else.
"""

from __future__ import annotations

import math
from datetime import datetime

import numpy as np

from ..clock import ensure_aware
from ..config import RetrievalConfig, TraceConfig
from ..embeddings import cosine
from ..memory.trace import trace_strength
from ..types import Affect, Belief, MemoryItem, MemoryState, RetrievalResult, ScoredMemory


def _clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(x)))


def _belief_values(beliefs: dict[str, Belief] | dict[str, float]) -> dict[str, float]:
    if not beliefs:
        return {}
    first = next(iter(beliefs.values()))
    if isinstance(first, Belief):
        return {axis: b.value for axis, b in beliefs.items()}  # type: ignore[union-attr]
    return {axis: float(v) for axis, v in beliefs.items()}  # type: ignore[arg-type]


def affect_context_similarity(
    z: Affect,
    memory: MemoryItem,
    query_scene: str,
    *,
    affect_weight: float = 0.72,
    scene_weight: float = 0.28,
) -> float:
    """Affect similarity plus a *scene-match* bonus.

    The scene term is deliberately a match score, not a learned similarity:
    1.0 for equal scene strings, 0.15 for different strings, 0.5 when either
    side is missing.  Do not describe it as a continuous scene similarity.
    """

    affect_sim = z.similarity(memory.affect)
    if query_scene and memory.scene:
        scene_match = 1.0 if query_scene == memory.scene else 0.15
    else:
        scene_match = 0.5
    return _clip(
        affect_weight * affect_sim + scene_weight * scene_match, 0.0, 1.0
    )


def confirmation_alignment(memory: MemoryItem, beliefs: dict[str, float]) -> float:
    """Cosine-like alignment between the memory's evidence and current beliefs."""

    pairs = [
        (float(memory.stance[axis]), float(beliefs[axis]))
        for axis in memory.stance
        if axis in beliefs
    ]
    if not pairs:
        return 0.0
    num = sum(e * b for e, b in pairs)
    den = math.sqrt(sum(e * e for e, _ in pairs) * sum(b * b for _, b in pairs))
    return 0.0 if den < 1e-9 else _clip(num / den, -1.0, 1.0)


def score_memory(
    memory: MemoryItem,
    *,
    query_embedding: np.ndarray | None,
    affect: Affect,
    beliefs: dict[str, Belief] | dict[str, float],
    now: datetime,
    trace_cfg: TraceConfig,
    retrieval_cfg: RetrievalConfig,
    scene: str = "",
) -> ScoredMemory:
    relevance = (
        cosine(query_embedding, np.asarray(memory.embedding, dtype=np.float32))
        if query_embedding is not None and memory.embedding is not None
        else 0.0
    )
    trace = trace_strength(memory, now, trace_cfg) / max(trace_cfg.max_strength, 1e-9)
    context = affect_context_similarity(
        affect,
        memory,
        scene,
        affect_weight=retrieval_cfg.context_affect_weight,
        scene_weight=retrieval_cfg.context_scene_weight,
    )
    confirmation = confirmation_alignment(memory, _belief_values(beliefs))
    unfinished = 1.0 if memory.unfinished else 0.0

    penalty = 0.0
    if memory.state is MemoryState.DORMANT:
        penalty += retrieval_cfg.dormant_penalty
    elif memory.state is MemoryState.COMPRESSED:
        penalty += retrieval_cfg.compressed_penalty

    score = (
        retrieval_cfg.w_relevance * relevance
        + retrieval_cfg.lambda_trace * trace
        + retrieval_cfg.lambda_context * context
        + retrieval_cfg.lambda_confirmation * confirmation
        + retrieval_cfg.lambda_unfinished * unfinished
        - penalty
    )
    return ScoredMemory(
        memory=memory,
        score=round(float(score), 6),
        components={
            "relevance": round(float(relevance), 6),
            "trace": round(float(trace), 6),
            "context": round(float(context), 6),
            "confirmation": round(float(confirmation), 6),
            "unfinished": unfinished,
            "status_penalty": round(penalty, 6),
            "raw_score": round(float(score), 6),
        },
    )


def _valid_at(memory: MemoryItem, when: datetime, *, include_invalid: bool) -> bool:
    start = memory.valid_from or memory.created_at
    if when < start:
        return False
    if memory.valid_to is not None and when > memory.valid_to:
        return False
    if not include_invalid and memory.status != "active":
        return False
    return True


def retrieve(
    memories: list[MemoryItem],
    *,
    query: str,
    query_embedding: np.ndarray | None,
    affect: Affect,
    beliefs: dict[str, Belief] | dict[str, float],
    now: datetime,
    trace_cfg: TraceConfig,
    retrieval_cfg: RetrievalConfig,
    scene: str = "",
    exclude_ids: set[str] | None = None,
    include_invalid: bool = False,
    as_of: datetime | None = None,
) -> RetrievalResult:
    now = ensure_aware(now)
    excluded = exclude_ids or set()
    scored = [
        score_memory(
            memory,
            query_embedding=query_embedding,
            affect=affect,
            beliefs=beliefs,
            now=now,
            trace_cfg=trace_cfg,
            retrieval_cfg=retrieval_cfg,
            scene=scene,
        )
        for memory in memories
        if memory.id not in excluded
        and _valid_at(
            memory,
            as_of or now,
            include_invalid=(include_invalid or as_of is not None),
        )
    ]
    scored.sort(key=lambda s: (s.score, s.components["relevance"]), reverse=True)
    candidates = scored[: max(retrieval_cfg.candidate_k, retrieval_cfg.top_k)]

    selected: list[ScoredMemory] = []
    pool = list(candidates)
    while pool and len(selected) < retrieval_cfg.top_k:
        best_idx = 0
        best_value = -float("inf")
        for idx, item in enumerate(pool):
            if not selected or retrieval_cfg.mmr_lambda >= 1.0:
                mmr = item.score
            else:
                sims = [
                    cosine(
                        np.asarray(item.memory.embedding, dtype=np.float32),
                        np.asarray(chosen.memory.embedding, dtype=np.float32),
                    )
                    for chosen in selected
                    if item.memory.embedding is not None and chosen.memory.embedding is not None
                ]
                max_sim = max(sims, default=0.0)
                mmr = retrieval_cfg.mmr_lambda * item.score - (
                    1.0 - retrieval_cfg.mmr_lambda
                ) * max(0.0, max_sim)
            if mmr > best_value:
                best_value = mmr
                best_idx = idx
        selected.append(pool.pop(best_idx))

    priming = (
        sum(s.components["trace"] for s in selected) / len(selected) if selected else 0.0
    )
    return RetrievalResult(
        query=query,
        selected=selected,
        candidates=candidates,
        priming_strength=round(priming, 6),
    )


def rank_of(result: RetrievalResult, memory_id: str) -> int | None:
    for idx, item in enumerate(result.candidates, start=1):
        if item.memory.id == memory_id:
            return idx
    return None


def alignment_of(result: RetrievalResult, beliefs: dict[str, Belief] | dict[str, float]) -> float:
    values = _belief_values(beliefs)
    if not result.selected:
        return 0.0
    return float(np.mean([confirmation_alignment(s.memory, values) for s in result.selected]))

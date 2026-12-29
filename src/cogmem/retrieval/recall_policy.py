"""Two-stage recall policy: gate -> rank -> margin -> top-p -> cap.

The key distinction:

- activation / relevance gate decides *whether anything is recalled*;
- confirmation / trace / unfinished decide *which* of the activated memories
  are ranked first;
- top-p / margin / k_max decide *how many*.

This module deliberately does not use confirmation in the gate or in the
nucleus probability, otherwise belief congruence could create recall from an
otherwise irrelevant cue.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from ..types import RetrievalResult, ScoredMemory


@dataclass(frozen=True)
class RecallPolicy:
    gate_threshold: float = 0.0
    gate_margin: float = 0.0
    margin: float = 0.05
    top_p: float = 1.0
    k_max: int = 6
    k_min: int = 0
    temperature: float = 0.20
    relevance_weight: float = 1.0
    context_weight: float = 0.5

    @classmethod
    def for_qwen(cls) -> "RecallPolicy":
        """Qwen 1024 calibration preset (gate 0.7)."""

        return cls(
            gate_threshold=0.7,
            top_p=1.0,
            k_max=6,
            k_min=0,
            margin=0.05,
        )


def _gate_score(item: ScoredMemory, policy: RecallPolicy) -> float:
    comp = item.components
    return (
        policy.relevance_weight * float(comp.get("relevance", 0.0))
        + policy.context_weight * float(comp.get("context", 0.0))
    )


def _softmax(values: list[float], temperature: float) -> list[float]:
    if not values:
        return []
    t = max(float(temperature), 1e-6)
    mx = max(values)
    exps = [math.exp((v - mx) / t) for v in values]
    total = sum(exps) or 1.0
    return [e / total for e in exps]


def apply_recall_policy(
    result: RetrievalResult, policy: RecallPolicy
) -> tuple[RetrievalResult, dict[str, Any]]:
    """Return a new result with variable-k selected memories + diagnostics."""

    candidates = list(result.candidates)
    if not candidates:
        result.selected = []
        return result, {
            "gate_max": None,
            "gate_threshold": policy.gate_threshold,
            "k": 0,
            "empty_reason": "no_candidates",
        }

    gate_scores = [_gate_score(c, policy) for c in candidates]
    gate_max = max(gate_scores)
    threshold = policy.gate_threshold
    if policy.gate_margin > 0:
        threshold = max(threshold, gate_max - policy.gate_margin)
    gated = [
        (c, g)
        for c, g in zip(candidates, gate_scores)
        if g >= threshold
    ]
    if not gated:
        result.selected = []
        return result, {
            "gate_max": round(gate_max, 6),
            "gate_threshold": round(threshold, 6),
            "k": 0,
            "empty_reason": "gate",
        }

    # Rank inside the gate; confirmation may affect order, not admission.
    gated.sort(key=lambda pair: pair[0].score, reverse=True)
    best = gated[0][0].score
    filtered = [pair for pair in gated if pair[0].score >= best - policy.margin]
    if not filtered:
        filtered = gated[:1]

    if policy.top_p >= 1.0:
        k = len(filtered)
    else:
        probs = _softmax([g for _, g in filtered], policy.temperature)
        cumulative = 0.0
        k = 0
        for p in probs:
            cumulative += p
            k += 1
            if cumulative >= policy.top_p:
                break
    k = max(policy.k_min, min(k, policy.k_max, len(filtered)))
    selected = [pair[0] for pair in filtered[:k]]
    result.selected = selected
    return result, {
        "gate_max": round(gate_max, 6),
        "gate_threshold": round(threshold, 6),
        "k": k,
        "candidate_count": len(filtered),
        "empty_reason": "" if k else "k_zero",
    }

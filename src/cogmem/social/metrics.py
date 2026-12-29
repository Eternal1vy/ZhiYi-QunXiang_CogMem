"""Macro-level metrics and SDQC expression alignment for SocialKernel.

These functions are deliberately independent of any particular scenario:
they consume per-round snapshots / expression records and return standard
measurable quantities.
"""

from __future__ import annotations

import math
from collections import Counter
from typing import Iterable, Mapping, Sequence

SDQC_LABELS = ("Support", "Deny", "Query", "Comment")


def mean_belief(agent_beliefs: Mapping[str, float]) -> float:
    return sum(agent_beliefs.values()) / len(agent_beliefs) if agent_beliefs else 0.0


def penetration(agent_beliefs: Mapping[str, float], threshold: float = 0.6) -> float:
    if not agent_beliefs:
        return 0.0
    return sum(1 for value in agent_beliefs.values() if value >= threshold) / len(agent_beliefs)


def series_from_snapshots(
    snapshots: Sequence[Mapping[str, object]], *, threshold: float = 0.6
) -> list[dict[str, float]]:
    series: list[dict[str, float]] = []
    for snapshot in snapshots:
        agents = snapshot.get("agents", [])
        beliefs = {
            str(a["id"]): float(a["belief"])
            for a in agents
            if isinstance(a, Mapping) and "id" in a and "belief" in a
        }
        series.append(
            {
                "round": int(snapshot.get("round", 0)),
                "mean_belief": round(mean_belief(beliefs), 6),
                "penetration": round(penetration(beliefs, threshold), 6),
            }
        )
    return series


def t50(series: Sequence[Mapping[str, float]], *, threshold: float = 0.5) -> int | None:
    """First round where penetration reaches ``threshold``."""
    for row in series:
        if float(row["penetration"]) >= threshold:
            return int(row["round"])
    return None


def half_life(
    series: Sequence[Mapping[str, float]],
    *,
    intervention_round: int,
    baseline_mean: float,
) -> int | None:
    """Rounds after intervention until mean belief halves its excess over baseline.

    Returns None if it never reaches the half-way point (censored).
    """
    post = next(
        (float(row["mean_belief"]) for row in series if int(row["round"]) == intervention_round),
        None,
    )
    if post is None:
        return None
    target = baseline_mean + 0.5 * (post - baseline_mean)
    for row in series:
        if int(row["round"]) > intervention_round and float(row["mean_belief"]) <= target:
            return int(row["round"]) - intervention_round
    return None


def intervention_efficacy(
    control: Sequence[Mapping[str, float]],
    treatment: Sequence[Mapping[str, float]],
    *,
    at_round: int | None = None,
    metric: str = "mean_belief",
) -> float:
    """Treatment - control, at the final common round if ``at_round`` omitted."""
    rounds = sorted({int(r["round"]) for r in control} & {int(r["round"]) for r in treatment})
    if not rounds:
        return 0.0
    selected = at_round if at_round is not None else rounds[-1]
    c = next((float(r[metric]) for r in control if int(r["round"]) == selected), 0.0)
    t = next((float(r[metric]) for r in treatment if int(r["round"]) == selected), 0.0)
    return round(t - c, 6)


def peak(series: Sequence[Mapping[str, float]], *, metric: str = "mean_belief") -> float:
    return round(max((float(r[metric]) for r in series), default=0.0), 6)


def persistence(series: Sequence[Mapping[str, float]], *, metric: str = "mean_belief") -> float:
    """Area under curve, normalized by number of rounds."""
    values = [float(r[metric]) for r in series]
    return round(sum(values) / len(values), 6) if values else 0.0


def sdqc(kind: str, stance: float) -> str:
    """Map a SocialKernel expression to a PHEME/RumourEval-style label."""
    kind = (kind or "").lower()
    if kind in {"debunk", "denial", "deny", "refute"}:
        return "Deny"
    if kind in {"question", "query", "ask"}:
        return "Query"
    if kind in {"rumor", "media", "support"} and stance >= 0.5:
        return "Support"
    return "Comment"


def sdqc_distribution(expressions: Iterable[Mapping[str, object]]) -> dict[str, float]:
    counts = Counter(str(e.get("sdqc", "Comment")) for e in expressions)
    total = sum(counts.values())
    return {label: counts.get(label, 0) / total for label in SDQC_LABELS} if total else {
        label: 0.0 for label in SDQC_LABELS
    }


def js_divergence(
    p: Mapping[str, float], q: Mapping[str, float], *, labels: Sequence[str] = SDQC_LABELS
) -> float:
    """Jensen-Shannon divergence (base 2), in [0, 1]."""
    pv = [float(p.get(label, 0.0)) for label in labels]
    qv = [float(q.get(label, 0.0)) for label in labels]
    if not pv or not qv:
        return 0.0
    sp, sq = sum(pv), sum(qv)
    if sp == 0 or sq == 0:
        return 1.0
    pv = [x / sp for x in pv]
    qv = [x / sq for x in qv]
    m = [(a + b) / 2 for a, b in zip(pv, qv)]

    def kl(a: Sequence[float], b: Sequence[float]) -> float:
        total = 0.0
        for x, y in zip(a, b):
            if x > 0:
                total += x * math.log(x / y, 2)
        return total

    return round(0.5 * kl(pv, m) + 0.5 * kl(qv, m), 6)

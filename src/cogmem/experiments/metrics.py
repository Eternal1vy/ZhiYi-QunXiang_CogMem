"""Small statistics helpers for experiment summaries.

We report means with percentile bootstrap intervals rather than p-values.  With
a handful of simulated seeds the interval is a descriptive stability check, not
a significance test; the experiment report must not overclaim.
"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Iterable, Sequence

import numpy as np


def clean(values: Iterable[float]) -> list[float]:
    return [float(v) for v in values if v is not None and not math.isnan(float(v))]


def mean_ci(values: Sequence[float], *, n_boot: int = 1000, seed: int = 7) -> dict[str, float]:
    data = np.asarray(clean(values), dtype=float)
    if data.size == 0:
        return {"mean": float("nan"), "lo": float("nan"), "hi": float("nan"), "n": 0.0}
    if data.size == 1:
        value = float(data[0])
        return {"mean": value, "lo": value, "hi": value, "n": 1.0}
    rng = np.random.default_rng(seed)
    means = np.empty(n_boot, dtype=float)
    for i in range(n_boot):
        means[i] = float(np.mean(rng.choice(data, size=data.size, replace=True)))
    return {
        "mean": round(float(np.mean(data)), 6),
        "lo": round(float(np.percentile(means, 2.5)), 6),
        "hi": round(float(np.percentile(means, 97.5)), 6),
        "n": float(data.size),
    }


def group_summary(
    rows: Iterable[dict[str, object]],
    *,
    group_keys: Sequence[str],
    metric_keys: Sequence[str],
) -> dict[str, dict[str, dict[str, float]]]:
    buckets: dict[tuple[str, ...], list[dict[str, object]]] = defaultdict(list)
    for row in rows:
        buckets[tuple(str(row.get(k, "")) for k in group_keys)].append(row)
    out: dict[str, dict[str, dict[str, float]]] = {}
    for key, items in buckets.items():
        label = "|".join(key)
        out[label] = {
            metric: mean_ci([float(item[metric]) for item in items if item.get(metric) is not None])
            for metric in metric_keys
        }
    return out


def did(cue_values: Sequence[float], control_values: Sequence[float]) -> list[float]:
    """Paired difference-in-differences for equal-length seed arrays."""

    n = min(len(cue_values), len(control_values))
    return [float(cue_values[i]) - float(control_values[i]) for i in range(n)]


def cohen_dz(diffs: Sequence[float]) -> float:
    """Paired effect size: mean difference / SD of differences."""

    data = np.asarray(clean(diffs), dtype=float)
    if data.size < 2:
        return 0.0
    std = float(np.std(data, ddof=1))
    return 0.0 if std < 1e-12 else float(np.mean(data) / std)


def paired_permutation_test(
    diffs: Sequence[float],
    *,
    n_perm: int = 5000,
    seed: int = 7,
) -> dict[str, float]:
    """Two-sided sign-flip test for paired differences.

    This is exact in spirit for small n and does not assume normality.  The
    returned p-value is still only as meaningful as the pairing design; it is
    not a substitute for independent human samples.
    """

    data = np.asarray(clean(diffs), dtype=float)
    if data.size == 0:
        return {"mean": float("nan"), "p": float("nan"), "n": 0.0, "dz": 0.0}
    observed = abs(float(np.mean(data)))
    if observed < 1e-12:
        return {
            "mean": 0.0,
            "p": 1.0,
            "n": float(data.size),
            "dz": 0.0,
        }
    rng = np.random.default_rng(seed)
    count = 0
    for _ in range(n_perm):
        signs = rng.choice([-1.0, 1.0], size=data.size)
        if abs(float(np.mean(data * signs))) >= observed:
            count += 1
    return {
        "mean": round(float(np.mean(data)), 6),
        "p": round((count + 1.0) / (n_perm + 1.0), 6),
        "n": float(data.size),
        "dz": round(cohen_dz(data), 6),
    }


def holm_bonferroni(p_values: dict[str, float]) -> dict[str, float]:
    """Holm step-down correction; returns adjusted p-values in the same keys."""

    items = sorted(
        ((key, float(value)) for key, value in p_values.items() if not math.isnan(float(value))),
        key=lambda item: item[1],
    )
    m = len(items)
    adjusted: dict[str, float] = {}
    running = 0.0
    for rank, (key, value) in enumerate(items):
        candidate = min(1.0, (m - rank) * value)
        running = max(running, candidate)
        adjusted[key] = round(running, 6)
    for key, value in p_values.items():
        adjusted.setdefault(key, 1.0 if math.isnan(float(value)) else round(float(value), 6))
    return adjusted

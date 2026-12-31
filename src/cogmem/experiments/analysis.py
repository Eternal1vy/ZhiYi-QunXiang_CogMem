"""Aggregate run rows into the summary structure consumed by ``runner.py``."""

from __future__ import annotations

from collections import defaultdict
from statistics import stdev
from typing import Any, Iterable

from .metrics import did as paired_differences
from .metrics import group_summary, mean_ci

_METRIC_KEYS: tuple[str, ...] = (
    "target_rank",
    "target_margin",
    "target_strength",
    "pulse_share",
    "delta_v",
    "delta_a",
    "delta_u",
    "temperature",
    "negative_share",
    "confirmation_alignment",
)


def summarize(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Group rows by ``condition|cue`` and compute descriptive summaries.

    Output shape:
      cells      -> condition|cue -> metric -> {mean, lo, hi, n}
      did        -> condition -> metric -> {mean, lo, hi, n}
      dispersion -> condition|cue -> metric -> SD across seeds
    """

    data = list(rows)
    cells = group_summary(
        data,
        group_keys=("condition", "cue"),
        metric_keys=_METRIC_KEYS,
    )

    by_condition_cue: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for row in data:
        by_condition_cue[str(row.get("condition", ""))][str(row.get("cue", ""))].append(row)

    did: dict[str, dict[str, dict[str, float]]] = {}
    for condition, cues in by_condition_cue.items():
        flashback = sorted(cues.get("flashback", []), key=lambda r: int(r.get("seed", 0)))
        control = sorted(cues.get("control", []), key=lambda r: int(r.get("seed", 0)))
        if not flashback or not control:
            continue
        n = min(len(flashback), len(control))
        condition_did: dict[str, dict[str, float]] = {}
        for metric in _METRIC_KEYS:
            diffs = paired_differences(
                [float(r[metric]) for r in flashback[:n] if r.get(metric) is not None],
                [float(r[metric]) for r in control[:n] if r.get(metric) is not None],
            )
            condition_did[metric] = mean_ci(diffs)
        did[condition] = condition_did

    dispersion: dict[str, dict[str, float]] = {}
    for key in cells:
        bucket = [
            row for row in data
            if f"{row.get('condition', '')}|{row.get('cue', '')}" == key
        ]
        dispersion[key] = {}
        for metric in _METRIC_KEYS:
            values = [float(r[metric]) for r in bucket if r.get(metric) is not None]
            dispersion[key][metric] = round(float(stdev(values)), 6) if len(values) > 1 else 0.0

    return {
        "cells": cells,
        "did": did,
        "dispersion": dispersion,
        "n_rows": float(len(data)),
    }

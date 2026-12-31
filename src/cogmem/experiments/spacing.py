"""Spacing effect: same total rehearsal dose, different temporal distribution.

Six controlled reactivations are either clustered near encoding (massed) or
spread across the retention interval (spaced).  The total number of pulses is
held constant; only their timing changes.  Final cue is retrieval-only.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Sequence

from ..embeddings import make_embedder
from ..personas import make_profile
from .flashback import run_scenario
from .metrics import mean_ci, paired_permutation_test
from .rehearsal import _review_days
from .robustness_scenarios import TEMPLATES, build_scenario

DEFAULT_TEMPLATES: tuple[str, ...] = ("workplace", "academic")
DEFAULT_DELAYS: tuple[int, ...] = (30, 90)
DEFAULT_CONDITIONS: tuple[str, ...] = ("full", "baseline_rag", "no_confirmation")
DOSE = 6


def schedule(cue_day: int, mode: str) -> tuple[int, ...]:
    if mode == "none":
        return ()
    if mode == "massed":
        return tuple(range(2, 2 + DOSE))
    if mode == "spaced":
        return _review_days(cue_day, DOSE)
    raise ValueError(f"unknown spacing mode: {mode}")


def run_spacing(*, seeds: int = 10, embedding_backend: str = "qwen") -> list[dict[str, Any]]:
    embedder = make_embedder(backend=embedding_backend)
    rows: list[dict[str, Any]] = []
    for template_name in DEFAULT_TEMPLATES:
        template = TEMPLATES[template_name]
        for delay in DEFAULT_DELAYS:
            scenario = build_scenario(template, cue_day=delay)
            for mode in ("none", "massed", "spaced"):
                days = schedule(delay, mode)
                for condition in DEFAULT_CONDITIONS:
                    for seed in range(seeds):
                        for cue in ("flashback", "control"):
                            row = run_scenario(
                                condition,
                                make_profile("neurotic"),
                                scenario,
                                seed=seed,
                                cue_kind=cue,
                                rehearsal_days=days,
                                auto_consolidate=False,
                                retrieval_only=True,
                                embedder=embedder,
                            )
                            row["spacing"] = mode
                            row["embedding_backend"] = embedding_backend
                            rows.append(row)
    return rows


def summarize_spacing(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    metrics = ("target_margin", "target_strength", "target_rank", "pulse_share")
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        key = f"{row['scenario']}|{int(row['cue_day'])}|{row['spacing']}|{row['condition']}|{row['cue']}"
        buckets[key].append(row)
    cells = {
        key: {
            metric: mean_ci([float(item[metric]) for item in items if item.get(metric) is not None])
            for metric in metrics
        }
        for key, items in buckets.items()
    }
    index = {
        (
            row["scenario"],
            int(row["cue_day"]),
            row["spacing"],
            row["condition"],
            row["cue"],
            int(row["seed"]),
        ): row
        for row in rows
    }
    scenarios = sorted({row["scenario"] for row in rows})
    delays = sorted({int(row["cue_day"]) for row in rows})
    seeds = sorted({int(row["seed"]) for row in rows})
    contrasts: dict[str, dict[str, float]] = {}
    for scenario in scenarios:
        for delay in delays:
            for metric in ("target_margin", "target_strength"):
                diffs = []
                for seed in seeds:
                    spaced = index.get((scenario, delay, "spaced", "full", "flashback", seed))
                    massed = index.get((scenario, delay, "massed", "full", "flashback", seed))
                    if spaced is not None and massed is not None:
                        diffs.append(float(spaced[metric]) - float(massed[metric]))
                stats = paired_permutation_test(diffs)
                stats.update(mean_ci(diffs))
                contrasts[f"{scenario}|{delay}|spaced_minus_massed|{metric}"] = stats
    return {
        "cells": cells,
        "contrasts": contrasts,
        "meta": {
            "scenarios": scenarios,
            "delays": delays,
            "seeds": seeds,
            "dose": DOSE,
            "embedding_backend": rows[0].get("embedding_backend", "hash") if rows else "hash",
            "n_runs": len(rows),
        },
    }

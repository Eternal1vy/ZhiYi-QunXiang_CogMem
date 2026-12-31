"""Dose with affect feedback: retrieval-only vs full chat at the final cue.

Earlier dose work replaced the final chat with `agent.recall` to isolate memory.
This study puts the affect loop back: the same controlled dose is probed once
with retrieval-only and once with a full `chat`, so we can see whether the
retrieved memory actually moves V-A-U / temperature.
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
DEFAULT_DOSES: tuple[int, ...] = (0, 9)
DEFAULT_CONDITIONS: tuple[str, ...] = ("full", "no_confirmation")
DOSES = (0, 9)


def run_dose_affect(*, seeds: int = 8, embedding_backend: str = "qwen") -> list[dict[str, Any]]:
    embedder = make_embedder(backend=embedding_backend)
    profile = make_profile("neurotic")
    rows: list[dict[str, Any]] = []
    for template_name in DEFAULT_TEMPLATES:
        template = TEMPLATES[template_name]
        for delay in DEFAULT_DELAYS:
            scenario = build_scenario(template, cue_day=delay)
            for dose in DOSES:
                days = _review_days(delay, dose)
                for condition in DEFAULT_CONDITIONS:
                    for seed in range(seeds):
                        for cue in ("flashback", "control"):
                            for mode, retrieval_only in (("retrieval", True), ("affect", False)):
                                row = run_scenario(
                                    condition,
                                    profile,
                                    scenario,
                                    seed=seed,
                                    cue_kind=cue,
                                    rehearsal_days=days,
                                    auto_consolidate=False,
                                    retrieval_only=retrieval_only,
                                    embedder=embedder,
                                )
                                row["probe_mode"] = mode
                                row["embedding_backend"] = embedding_backend
                                rows.append(row)
    return rows


def summarize_dose_affect(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    metrics = (
        "target_margin",
        "target_rank",
        "target_strength",
        "delta_v",
        "delta_a",
        "delta_u",
        "recall_valence",
        "temperature",
        "system2",
    )
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        key = (
            f"{row['scenario']}|{int(row['cue_day'])}|{int(row['rehearsal_dose'])}|"
            f"{row['probe_mode']}|{row['condition']}|{row['cue']}"
        )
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
            int(row["rehearsal_dose"]),
            row["probe_mode"],
            row["condition"],
            row["cue"],
            int(row["seed"]),
        ): row
        for row in rows
    }
    scenarios = sorted({row["scenario"] for row in rows})
    delays = sorted({int(row["cue_day"]) for row in rows})
    seeds = sorted({int(row["seed"]) for row in rows})

    # Affect - retrieval at the same dose/condition (target margin) and
    # dose 9 - 0 in the affect mode (does rehearsal change the emotional jump?).
    effects: dict[str, dict[str, float]] = {}
    for dose in DOSES:
        for metric in ("target_margin", "delta_v", "recall_valence"):
            diffs = []
            for scenario in scenarios:
                for delay in delays:
                    for seed in seeds:
                        a = index.get((scenario, delay, dose, "affect", "full", "flashback", seed))
                        b = index.get((scenario, delay, dose, "retrieval", "full", "flashback", seed))
                        if a is not None and b is not None:
                            diffs.append(float(a[metric]) - float(b[metric]))
            stats = paired_permutation_test(diffs)
            stats.update(mean_ci(diffs))
            effects[f"affect_minus_retrieval|dose={dose}|{metric}"] = stats

    for metric in ("delta_v", "delta_a", "target_margin", "recall_valence"):
        diffs = []
        for scenario in scenarios:
            for delay in delays:
                for seed in seeds:
                    a = index.get((scenario, delay, 9, "affect", "full", "flashback", seed))
                    b = index.get((scenario, delay, 0, "affect", "full", "flashback", seed))
                    if a is not None and b is not None:
                        diffs.append(float(a[metric]) - float(b[metric]))
        stats = paired_permutation_test(diffs)
        stats.update(mean_ci(diffs))
        effects[f"dose9_minus_0|affect|{metric}"] = stats

    return {
        "cells": cells,
        "effects": effects,
        "meta": {
            "scenarios": scenarios,
            "delays": delays,
            "doses": list(DOSES),
            "seeds": seeds,
            "embedding_backend": rows[0].get("embedding_backend", "hash") if rows else "hash",
            "n_runs": len(rows),
        },
    }

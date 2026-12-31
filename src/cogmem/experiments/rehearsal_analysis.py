"""Summaries for the explicit rehearsal-dose experiment."""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Sequence

from .metrics import holm_bonferroni, mean_ci, paired_permutation_test

CELL_METRICS: tuple[str, ...] = (
    "target_rank",
    "target_margin",
    "target_strength",
    "pulse_share",
    "target_pulses",
    "confirmation_alignment",
)

CONDITION_METRICS: tuple[tuple[str, str], ...] = (
    ("baseline_rag", "target_margin"),
    ("no_confirmation", "target_margin"),
    ("exponential", "target_margin"),
    ("exponential", "target_strength"),
)


def _key(row: dict[str, Any]) -> str:
    return (
        f"{row['scenario']}|{int(row['cue_day'])}|{int(row['rehearsal_dose'])}|"
        f"{row['condition']}|{row['cue']}"
    )


def _index(rows: Sequence[dict[str, Any]]) -> dict[tuple[str, int, int, str, str, int], dict[str, Any]]:
    return {
        (
            str(row["scenario"]),
            int(row["cue_day"]),
            int(row["rehearsal_dose"]),
            str(row["condition"]),
            str(row["cue"]),
            int(row["seed"]),
        ): row
        for row in rows
    }


def summarize_rehearsal(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        buckets[_key(row)].append(row)
    cells = {
        key: {
            metric: mean_ci([float(item[metric]) for item in items if item.get(metric) is not None])
            for metric in CELL_METRICS
        }
        for key, items in buckets.items()
    }

    index = _index(rows)
    scenarios = sorted({str(row["scenario"]) for row in rows})
    delays = sorted({int(row["cue_day"]) for row in rows})
    doses = sorted({int(row["rehearsal_dose"]) for row in rows})
    seeds = sorted({int(row["seed"]) for row in rows})

    comparisons: dict[str, dict[str, float]] = {}
    for scenario in scenarios:
        for delay in delays:
            for dose in doses:
                for other, metric in CONDITION_METRICS:
                    diffs = [
                        float(index[key][metric]) - float(index[(*key[:3], other, "flashback", key[-1])][metric])
                        for key in index
                        if key[0] == scenario
                        and key[1] == delay
                        and key[2] == dose
                        and key[3] == "full"
                        and key[4] == "flashback"
                        and (*key[:3], other, "flashback", key[-1]) in index
                    ]
                    stats = paired_permutation_test(diffs)
                    stats.update(mean_ci(diffs))
                    comparisons[
                        f"{scenario}|{delay}|{dose}|full_vs_{other}|{metric}"
                    ] = stats

    p_adj = holm_bonferroni({key: value["p"] for key, value in comparisons.items()})
    for key, value in comparisons.items():
        value["p_holm"] = p_adj.get(key, 1.0)

    # Dose response: mean target margin/strength for the full model at each dose.
    dose_response: dict[str, dict[str, float]] = {}
    for scenario in scenarios:
        for delay in delays:
            for dose in doses:
                cell = cells.get(f"{scenario}|{delay}|{dose}|full|flashback")
                if cell:
                    dose_response[f"{scenario}|{delay}|{dose}"] = {
                        metric: cell[metric]["mean"] for metric in CELL_METRICS
                    }

    # Overall paired effect (full - ablation), pooled over content/delay/dose.
    overall: dict[str, dict[str, float]] = {}
    for other, metric in CONDITION_METRICS:
        diffs = []
        cell_means = []
        for scenario in scenarios:
            for delay in delays:
                for dose in doses:
                    local = []
                    for seed in seeds:
                        a = index.get((scenario, delay, dose, "full", "flashback", seed))
                        b = index.get((scenario, delay, dose, other, "flashback", seed))
                        if a is not None and b is not None:
                            local.append(float(a[metric]) - float(b[metric]))
                    if local:
                        diffs.extend(local)
                        cell_means.append(sum(local) / len(local))
        stats = paired_permutation_test(diffs)
        stats.update(mean_ci(diffs))
        stats["positive_cells"] = float(sum(1 for x in cell_means if x > 0))
        stats["n_cells"] = float(len(cell_means))
        overall[f"full_vs_{other}|{metric}"] = stats
    p_adj = holm_bonferroni({key: value["p"] for key, value in overall.items()})
    for key, value in overall.items():
        value["p_holm"] = p_adj.get(key, 1.0)

    # Dose 9 - dose 0 within full: does controlled rehearsal move the probe?
    dose_deltas: dict[str, dict[str, float]] = {}
    for metric in ("target_margin", "target_strength"):
        diffs = []
        for scenario in scenarios:
            for delay in delays:
                for seed in seeds:
                    high = index.get((scenario, delay, max(doses), "full", "flashback", seed))
                    low = index.get((scenario, delay, min(doses), "full", "flashback", seed))
                    if high is not None and low is not None:
                        diffs.append(float(high[metric]) - float(low[metric]))
        stats = paired_permutation_test(diffs)
        stats.update(mean_ci(diffs))
        dose_deltas[metric] = stats

    return {
        "cells": cells,
        "comparisons": comparisons,
        "overall": overall,
        "dose_response": dose_response,
        "dose_deltas": dose_deltas,
        "meta": {
            "scenarios": scenarios,
            "delays": delays,
            "doses": doses,
            "seeds": seeds,
            "n_runs": len(rows),
        },
    }

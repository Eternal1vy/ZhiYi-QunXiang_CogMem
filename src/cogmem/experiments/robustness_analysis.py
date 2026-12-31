"""Summaries and paired tests for the robustness grid.

The grid is a repeated-measures design: scenario, delay and condition are crossed,
and seeds are paired across conditions/cues.  We therefore report:

* cell means with bootstrap intervals;
* paired sign-flip tests for full-vs-ablation;
* sign consistency across the 3 x 3 content/delay cells;
* Holm-adjusted p-values for the family of ablations.

The tests are still on simulated seeds, so they answer "is the simulation
stable?" rather than "is this true of people?".
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Sequence

from .metrics import holm_bonferroni, mean_ci, paired_permutation_test

CELL_METRICS: tuple[str, ...] = (
    "target_rank",
    "target_margin",
    "target_strength",
    "pulse_share",
    "target_selections",
    "negative_share",
    "delta_v",
    "delta_a",
    "delta_u",
    "temperature",
    "system2",
)

COMPARISONS: tuple[tuple[str, str], ...] = (
    ("baseline_rag", "target_margin"),
    ("baseline_rag", "delta_v"),
    ("no_confirmation", "target_margin"),
    ("no_confirmation", "delta_v"),
    ("no_flashback", "target_strength"),
    ("no_flashback", "target_margin"),
    ("exponential", "target_strength"),
    ("exponential", "target_margin"),
)


def _predicted_sign(metric: str) -> float:
    """Direction in which the full model should exceed the ablated model."""

    # A more negative cue-control ΔV is the predicted flashback direction.
    return -1.0 if metric in {"delta_v", "delta_a", "negative_share"} else 1.0


def _cell_key(row: dict[str, Any]) -> str:
    return f"{row['scenario']}|{int(row['cue_day'])}|{row['condition']}|{row['cue']}"


def _index(rows: Sequence[dict[str, Any]]) -> dict[tuple[str, int, str, str, int], dict[str, Any]]:
    out: dict[tuple[str, int, str, str, int], dict[str, Any]] = {}
    for row in rows:
        out[
            (
                str(row["scenario"]),
                int(row["cue_day"]),
                str(row["condition"]),
                str(row["cue"]),
                int(row["seed"]),
            )
        ] = row
    return out


def _paired_values(
    index: dict[tuple[str, int, str, str, int], dict[str, Any]],
    *,
    scenario: str,
    cue_day: int,
    condition_a: str,
    condition_b: str,
    cue: str,
    metric: str,
    seeds: Sequence[int],
) -> list[float]:
    values: list[float] = []
    for seed in seeds:
        a = index.get((scenario, cue_day, condition_a, cue, seed))
        b = index.get((scenario, cue_day, condition_b, cue, seed))
        if a is None or b is None:
            continue
        va, vb = a.get(metric), b.get(metric)
        if va is None or vb is None:
            continue
        values.append(float(va) - float(vb))
    return values


def summarize_robustness(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    cells: dict[str, dict[str, dict[str, float]]] = {}
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        buckets[_cell_key(row)].append(row)
    for key, items in buckets.items():
        cells[key] = {
            metric: mean_ci([float(item[metric]) for item in items if item.get(metric) is not None])
            for metric in CELL_METRICS
        }

    index = _index(rows)
    scenarios = sorted({str(row["scenario"]) for row in rows})
    delays = sorted({int(row["cue_day"]) for row in rows})
    seeds = sorted({int(row["seed"]) for row in rows})

    comparisons: dict[str, dict[str, float]] = {}
    for scenario in scenarios:
        for delay in delays:
            for other, metric in COMPARISONS:
                diffs = _paired_values(
                    index,
                    scenario=scenario,
                    cue_day=delay,
                    condition_a="full",
                    condition_b=other,
                    cue="flashback",
                    metric=metric,
                    seeds=seeds,
                )
                stats = paired_permutation_test(diffs)
                stats.update(mean_ci(diffs))
                sign = _predicted_sign(metric)
                stats["positive_share"] = (
                    round(sum(1 for x in diffs if sign * x > 0) / len(diffs), 6)
                    if diffs
                    else 0.0
                )
                comparisons[f"{scenario}|{delay}|full_vs_{other}|{metric}"] = stats

    p_values = {key: value["p"] for key, value in comparisons.items()}
    adjusted = holm_bonferroni(p_values)
    for key, value in comparisons.items():
        value["p_holm"] = adjusted.get(key, 1.0)

    # Paired cue-control effect: the same history, only the final cue changes.
    cue_effects: dict[str, dict[str, float]] = {}
    for scenario in scenarios:
        for delay in delays:
            for condition in sorted({str(row["condition"]) for row in rows}):
                for metric in ("delta_v", "delta_a", "target_margin"):
                    cue_diffs = []
                    for seed in seeds:
                        flash = index.get((scenario, delay, condition, "flashback", seed))
                        control = index.get((scenario, delay, condition, "control", seed))
                        if flash is None or control is None:
                            continue
                        cue_diffs.append(float(flash[metric]) - float(control[metric]))
                    stats = paired_permutation_test(cue_diffs)
                    stats.update(mean_ci(cue_diffs))
                    cue_effects[f"{scenario}|{delay}|{condition}|{metric}"] = stats

    # Collapse the nine content/delay cells: sign consistency is more useful
    # than a single pooled p-value because the cells share seeds.
    overall: dict[str, dict[str, float]] = {}
    for other, metric in COMPARISONS:
        cell_means: list[float] = []
        all_diffs: list[float] = []
        for scenario in scenarios:
            for delay in delays:
                diffs = _paired_values(
                    index,
                    scenario=scenario,
                    cue_day=delay,
                    condition_a="full",
                    condition_b=other,
                    cue="flashback",
                    metric=metric,
                    seeds=seeds,
                )
                all_diffs.extend(diffs)
                if diffs:
                    cell_means.append(sum(diffs) / len(diffs))
        stats = paired_permutation_test(all_diffs)
        stats.update(mean_ci(all_diffs))
        sign = _predicted_sign(metric)
        stats["positive_cells"] = float(sum(1 for x in cell_means if sign * x > 0))
        stats["n_cells"] = float(len(cell_means))
        overall[f"full_vs_{other}|{metric}"] = stats

    overall_adjusted = holm_bonferroni({key: value["p"] for key, value in overall.items()})
    for key, value in overall.items():
        value["p_holm"] = overall_adjusted.get(key, 1.0)

    return {
        "cells": cells,
        "comparisons": comparisons,
        "cue_effects": cue_effects,
        "overall": overall,
        "meta": {
            "scenarios": scenarios,
            "delays": delays,
            "seeds": seeds,
            "memory_mode": sorted({str(row.get("memory_mode", "dense")) for row in rows})[0],
            "n_runs": len(rows),
        },
    }


def compare_modes(
    dense_rows: Sequence[dict[str, Any]],
    sparse_rows: Sequence[dict[str, Any]],
    *,
    condition: str = "full",
    cue: str = "flashback",
    metrics: Sequence[str] = ("target_strength", "target_margin", "target_selections", "delta_v"),
) -> dict[str, dict[str, float]]:
    """Paired dense-minus-sparse contrast, matched on scenario/delay/seed."""

    def index(rows: Sequence[dict[str, Any]]) -> dict[tuple[str, int, int], dict[str, Any]]:
        return {
            (str(row["scenario"]), int(row["cue_day"]), int(row["seed"])): row
            for row in rows
            if row["condition"] == condition and row["cue"] == cue
        }

    dense = index(dense_rows)
    sparse = index(sparse_rows)
    keys = sorted(set(dense) & set(sparse))
    out: dict[str, dict[str, float]] = {}
    for metric in metrics:
        diffs = [
            float(dense[key][metric]) - float(sparse[key][metric])
            for key in keys
            if dense[key].get(metric) is not None and sparse[key].get(metric) is not None
        ]
        stats = paired_permutation_test(diffs)
        stats.update(mean_ci(diffs))
        out[metric] = stats
    return out

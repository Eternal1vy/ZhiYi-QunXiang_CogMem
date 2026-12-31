"""Real-embedding comparison: hashing vs Qwen3.7 (or local BGE).

Qwen3.7-text-embedding is called through the Qianwen OpenAI-compatible endpoint.
The local BGE backend remains available as an offline fallback; DeepSeek chat is
used for LLM calls only (it has no public embeddings endpoint).
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Sequence

from ..embeddings import make_embedder
from .metrics import mean_ci, paired_permutation_test
from .robustness import run_robustness

DEFAULT_TEMPLATES: tuple[str, ...] = ("workplace", "academic")
DEFAULT_DELAYS: tuple[int, ...] = (30, 90)
DEFAULT_CONDITIONS: tuple[str, ...] = ("full", "baseline_rag", "no_confirmation")


def run_embedding_compare(
    *,
    seeds: int = 8,
    backends: tuple[str, ...] = ("hash", "qwen"),
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for backend in backends:
        embedder = make_embedder(backend=backend)
        subset = run_robustness(
            seeds=seeds,
            cue_days=DEFAULT_DELAYS,
            template_names=DEFAULT_TEMPLATES,
            condition_names=DEFAULT_CONDITIONS,
            profile_names=("neurotic",),
            embedder=embedder,
        )
        for row in subset:
            row["embedding_backend"] = backend
            row["embedding_dim"] = int(getattr(embedder, "dim", 0))
        rows.extend(subset)
    return rows


def summarize_embedding_compare(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    cells: dict[str, dict[str, dict[str, float]]] = {}
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        key = (
            f"{row['embedding_backend']}|{row['scenario']}|{int(row['cue_day'])}|"
            f"{row['condition']}|{row['cue']}"
        )
        buckets[key].append(row)
    metrics = ("target_margin", "target_rank", "target_strength", "delta_v", "confirmation_alignment")
    for key, items in buckets.items():
        cells[key] = {
            metric: mean_ci([float(item[metric]) for item in items if item.get(metric) is not None])
            for metric in metrics
        }

    index = {
        (
            row["embedding_backend"],
            row["scenario"],
            int(row["cue_day"]),
            row["condition"],
            row["cue"],
            int(row["seed"]),
        ): row
        for row in rows
    }
    scenarios = sorted({row["scenario"] for row in rows})
    delays = sorted({int(row["cue_day"]) for row in rows})
    seeds = sorted({int(row["seed"]) for row in rows})
    available = sorted({row["embedding_backend"] for row in rows})
    real_backend = next((b for b in available if b != "hash"), "hash")
    contrasts: dict[str, dict[str, float]] = {}
    for scenario in scenarios:
        for delay in delays:
            for condition in DEFAULT_CONDITIONS:
                for metric in ("target_margin", "target_rank", "delta_v"):
                    diffs = []
                    for seed in seeds:
                        a = index.get((real_backend, scenario, delay, condition, "flashback", seed))
                        b = index.get(("hash", scenario, delay, condition, "flashback", seed))
                        if a is not None and b is not None:
                            diffs.append(float(a[metric]) - float(b[metric]))
                    stats = paired_permutation_test(diffs)
                    stats.update(mean_ci(diffs))
                    contrasts[f"{scenario}|{delay}|{condition}|{metric}"] = stats

    overall: dict[str, dict[str, float]] = {}
    for metric in ("target_margin", "target_rank", "delta_v"):
        diffs = []
        for scenario in scenarios:
            for delay in delays:
                for seed in seeds:
                    a = index.get((real_backend, scenario, delay, "full", "flashback", seed))
                    b = index.get(("hash", scenario, delay, "full", "flashback", seed))
                    if a is not None and b is not None:
                        diffs.append(float(a[metric]) - float(b[metric]))
        stats = paired_permutation_test(diffs)
        stats.update(mean_ci(diffs))
        overall[metric] = stats

    gaps: dict[str, dict[str, float]] = {}
    for backend in available:
        diffs = []
        for scenario in scenarios:
            for delay in delays:
                for seed in seeds:
                    full = index.get((backend, scenario, delay, "full", "flashback", seed))
                    base = index.get((backend, scenario, delay, "baseline_rag", "flashback", seed))
                    if full is not None and base is not None:
                        diffs.append(float(full["target_margin"]) - float(base["target_margin"]))
        gaps[backend] = {"full_minus_baseline_margin": mean_ci(diffs)}

    return {
        "cells": cells,
        "contrasts": contrasts,
        "overall": overall,
        "gaps": gaps,
        "meta": {
            "scenarios": scenarios,
            "delays": delays,
            "seeds": seeds,
            "n_runs": len(rows),
            "backends": available,
            "real_backend": real_backend,
        },
    }

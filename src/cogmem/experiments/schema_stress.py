"""Single-agent Track B stress test: gradual vs abrupt schema violation.

Both conditions deliver the *same total negative evidence* to two belief axes
over ten events.  Only the temporal distribution differs:

* gradual: ten medium violations;
* abrupt: one extreme violation plus nine small ones;
* control: no evidence.

The harness calls the same `BeliefUpdater` and `BeliefGraph` used by the agent,
but does not generate text.  This isolates precision-gated belief dynamics from
the LLM and from Track A/C.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np

from ..config import SchemaConfig
from ..personas import make_profile
from ..schema import BeliefGraph, BeliefUpdater
from .metrics import mean_ci, paired_permutation_test

STEPS = 10
TOTAL_TRUST = -3.0
TOTAL_WORLD = -1.5


@dataclass(frozen=True)
class Sequence:
    name: str
    evidence: tuple[tuple[float, float], ...]
    uncertainty: tuple[float, ...]


def _sequence(name: str) -> Sequence:
    if name == "control":
        return Sequence(name, tuple((0.0, 0.0) for _ in range(STEPS)), tuple(0.30 for _ in range(STEPS)))
    if name == "gradual":
        return Sequence(
            name,
            tuple((TOTAL_TRUST / STEPS, TOTAL_WORLD / STEPS) for _ in range(STEPS)),
            tuple(0.45 for _ in range(STEPS)),
        )
    if name == "abrupt":
        first = (TOTAL_TRUST * 0.34, TOTAL_WORLD * 0.34)
        rest_t = (TOTAL_TRUST - first[0]) / (STEPS - 1)
        rest_w = (TOTAL_WORLD - first[1]) / (STEPS - 1)
        evidence = (first,) + tuple((rest_t, rest_w) for _ in range(STEPS - 1))
        uncertainty = (0.90,) + tuple(0.45 for _ in range(STEPS - 1))
        return Sequence(name, evidence, uncertainty)
    raise ValueError(f"unknown sequence: {name}")


def run_schema_stress(
    *,
    seeds: int = 30,
    schema_cfg: SchemaConfig | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    cfg = schema_cfg or SchemaConfig(graph_edge_decay=0.75, graph_prune=0.15)
    for condition in ("control", "gradual", "abrupt"):
        sequence = _sequence(condition)
        for seed in range(seeds):
            rng = np.random.default_rng(seed)
            profile = make_profile("balanced")
            beliefs = {
                axis: belief.model_copy(
                    update={"confidence": float(np.clip(belief.confidence + rng.normal(0, 0.04), 0.15, 0.95))}
                )
                for axis, belief in profile.personality.beliefs.items()
            }
            personality = profile.personality.model_copy(update={"beliefs": beliefs})
            graph = BeliefGraph()
            updater = BeliefUpdater(cfg)
            trajectory: list[dict[str, float]] = []
            accommodations = 0
            fractured_steps = 0
            max_jump = 0.0
            path_length = 0.0
            for step, (evidence, uncertainty) in enumerate(
                zip(sequence.evidence, sequence.uncertainty)
            ):
                personality, outcome = updater.update(
                    personality,
                    {
                        "people_trustworthy": evidence[0],
                        "world_benevolent": evidence[1],
                    },
                    uncertainty=uncertainty,
                    graph=graph,
                )
                step_updates = outcome.updates
                jump = max((abs(u.after - u.before) for u in step_updates), default=0.0)
                max_jump = max(max_jump, jump)
                path_length += sum(abs(u.after - u.before) for u in step_updates)
                accommodations += sum(1 for u in step_updates if u.mode == "accommodate")
                fractured_steps += int(outcome.fractured)
                topo = graph.topology()
                trajectory.append(
                    {
                        "step": float(step + 1),
                        "trust": personality.belief("people_trustworthy").value,
                        "world": personality.belief("world_benevolent").value,
                        "trust_confidence": personality.belief("people_trustworthy").confidence,
                        "components": topo["components"],
                        "edges": topo["edge_count"],
                        "max_jump": jump,
                        "accommodated": float(any(u.mode == "accommodate" for u in step_updates)),
                    }
                )
            final = personality.belief("people_trustworthy")
            world = personality.belief("world_benevolent")
            initial_trust = beliefs["people_trustworthy"].value
            initial_world = beliefs["world_benevolent"].value
            rows.append(
                {
                    "condition": condition,
                    "seed": seed,
                    "final_trust": round(final.value, 6),
                    "final_world": round(world.value, 6),
                    "final_trust_change": round(abs(final.value - initial_trust), 6),
                    "final_world_change": round(abs(world.value - initial_world), 6),
                    "final_trust_confidence": round(final.confidence, 6),
                    "path_length": round(path_length, 6),
                    "max_jump": round(max_jump, 6),
                    "accommodations": float(accommodations),
                    "fractured_steps": float(fractured_steps),
                    "final_components": float(graph.topology()["components"]),
                    "final_edges": float(graph.topology()["edge_count"]),
                    "trajectory": trajectory,
                }
            )
    return rows


def summarize_schema_stress(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    metrics = (
        "final_trust",
        "final_world",
        "final_trust_change",
        "final_world_change",
        "final_trust_confidence",
        "path_length",
        "max_jump",
        "accommodations",
        "fractured_steps",
        "final_components",
        "final_edges",
    )
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        buckets[str(row["condition"])].append(row)
    cells = {
        condition: {
            metric: mean_ci([float(row[metric]) for row in items]) for metric in metrics
        }
        for condition, items in buckets.items()
    }

    index = {(row["condition"], int(row["seed"])): row for row in rows}
    seeds = sorted({int(row["seed"]) for row in rows})
    paired = {}
    for metric in (
        "final_trust_change",
        "final_world_change",
        "path_length",
        "max_jump",
        "accommodations",
        "final_components",
    ):
        diffs = [
            float(index[("abrupt", seed)][metric]) - float(index[("gradual", seed)][metric])
            for seed in seeds
            if ("abrupt", seed) in index and ("gradual", seed) in index
        ]
        stats = paired_permutation_test(diffs)
        stats.update(mean_ci(diffs))
        paired[f"abrupt_minus_gradual|{metric}"] = stats
    return {
        "cells": cells,
        "paired": paired,
        "meta": {
            "seeds": seeds,
            "steps": STEPS,
            "total_trust_evidence": TOTAL_TRUST,
            "total_world_evidence": TOTAL_WORLD,
            "n_runs": len(rows),
        },
    }

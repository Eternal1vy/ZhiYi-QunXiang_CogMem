"""Weight sensitivity for the unified retrieval score.

We run the history once, then replay the final cue under a grid of
`lambda_trace x lambda_confirmation` values.  The replay is retrieval-only: no
generation, no SDE update, no encoding.  This isolates the scoring function from
the rest of the loop.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Sequence

from ..embeddings import make_embedder
from ..memory.trace import consolidate, trace_strength
from ..personas import make_profile
from ..retrieval import rank_of
from .flashback import make_agent
from .metrics import mean_ci
from .rehearsal import _review_days
from .robustness_scenarios import TEMPLATES, build_scenario
from .scenarios import at

TRACE_WEIGHTS: tuple[float, ...] = (0.0, 0.15, 0.30, 0.50, 0.80)
CONFIRMATION_WEIGHTS: tuple[float, ...] = (0.0, 0.125, 0.25, 0.40)
CONTEXT_WEIGHT = 0.30
DOSE = 6


def run_weight_sensitivity(*, seeds: int = 8, embedding_backend: str = "qwen") -> list[dict[str, Any]]:
    embedder = make_embedder(backend=embedding_backend)
    profile = make_profile("neurotic")
    rows: list[dict[str, Any]] = []
    for template_name in ("workplace", "academic"):
        template = TEMPLATES[template_name]
        for delay in (30, 90):
            scenario = build_scenario(template, cue_day=delay)
            days = _review_days(delay, DOSE)
            for seed in range(seeds):
                from .conditions import BY_NAME

                agent, store = make_agent(
                    BY_NAME["full"],
                    profile,
                    seed=seed,
                    auto_consolidate=False,
                    embedder=embedder,
                )
                try:
                    target_id = ""
                    for idx, event in enumerate(scenario.history):
                        reply = agent.chat(
                            event.text,
                            scene=event.scene,
                            tags=list(event.tags),
                            observed_affect=event.affect,
                            unfinished=event.unfinished,
                            now=at(event.offset_days),
                        )
                        if idx == scenario.target_index:
                            target_id = reply.meta["memory_id"]
                    target = store.get(target_id)
                    if target is None:
                        continue
                    for day in days:
                        target = consolidate(target, at(day), agent.trace_cfg, reason="rehearsal")
                    store.upsert(target)
                    for trace_weight in TRACE_WEIGHTS:
                        for conf_weight in CONFIRMATION_WEIGHTS:
                            cfg = agent.retrieval_cfg.model_copy(
                                update={
                                    "lambda_trace": trace_weight,
                                    "lambda_confirmation": conf_weight,
                                    "lambda_context": CONTEXT_WEIGHT,
                                }
                            )
                            agent.retrieval_cfg = cfg
                            for cue_kind, cue in (("flashback", scenario.cue), ("control", scenario.control)):
                                result = agent.recall(
                                    cue.text,
                                    scene=cue.scene,
                                    now=at(cue.offset_days),
                                )
                                target_scored = next(
                                    (s for s in result.candidates if s.memory.id == target_id),
                                    None,
                                )
                                others = [
                                    s.score for s in result.candidates if s.memory.id != target_id
                                ]
                                rank = rank_of(result, target_id)
                                rows.append(
                                    {
                                        "scenario": template_name,
                                        "delay": float(delay),
                                        "seed": seed,
                                        "condition": "full",
                                        "cue": cue_kind,
                                        "embedding_backend": embedding_backend,
                                        "lambda_trace": trace_weight,
                                        "lambda_confirmation": conf_weight,
                                        "lambda_context": CONTEXT_WEIGHT,
                                        "target_rank": float(rank if rank is not None else 999.0),
                                        "target_margin": (
                                            target_scored.score - max(others)
                                            if target_scored is not None and others
                                            else float("nan")
                                        ),
                                        "target_score": target_scored.score if target_scored else float("nan"),
                                        "trace_component": (
                                            target_scored.components["trace"] if target_scored else 0.0
                                        ),
                                        "confirmation_component": (
                                            target_scored.components["confirmation"] if target_scored else 0.0
                                        ),
                                        "target_strength": round(
                                            trace_strength(target, at(cue.offset_days), agent.trace_cfg), 6
                                        ),
                                    }
                                )
                finally:
                    store.close()
    return rows


def summarize_weight_sensitivity(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    # Aggregate over scenarios/delays/seeds for the flashback cue.
    buckets: dict[tuple[float, float], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row["cue"] != "flashback":
            continue
        buckets[(float(row["lambda_trace"]), float(row["lambda_confirmation"]))].append(row)
    grid: dict[str, dict[str, float]] = {}
    for (trace, conf), items in buckets.items():
        grid[f"{trace}|{conf}"] = {
            "target_margin": mean_ci([float(x["target_margin"]) for x in items])["mean"],
            "target_rank": mean_ci([float(x["target_rank"]) for x in items])["mean"],
            "top1_share": round(
                sum(1 for x in items if float(x["target_rank"]) <= 1.0) / len(items), 6
            ),
            "n": float(len(items)),
        }

    # For each trace weight, the minimum confirmation weight that gets rank 1.
    threshold: dict[str, float] = {}
    for trace in TRACE_WEIGHTS:
        choices = [
            conf
            for conf in CONFIRMATION_WEIGHTS
            if grid.get(f"{trace}|{conf}", {}).get("target_rank", 999) <= 1.0
        ]
        threshold[f"{trace}"] = min(choices) if choices else float("nan")

    # Paired effect of adding confirmation at fixed trace, and trace at fixed conf.
    paired: dict[str, dict[str, float]] = {}
    index = {
        (row["scenario"], row["delay"], row["seed"], row["cue"], row["lambda_trace"], row["lambda_confirmation"]): row
        for row in rows
    }
    scenarios = sorted({row["scenario"] for row in rows})
    delays = sorted({float(row["delay"]) for row in rows})
    seeds = sorted({int(row["seed"]) for row in rows})
    for trace in TRACE_WEIGHTS:
        for metric in ("target_margin", "target_rank"):
            diffs = []
            for scenario in scenarios:
                for delay in delays:
                    for seed in seeds:
                        a = index.get((scenario, delay, seed, "flashback", trace, 0.25))
                        b = index.get((scenario, delay, seed, "flashback", trace, 0.0))
                        if a is not None and b is not None:
                            diffs.append(float(a[metric]) - float(b[metric]))
            paired[f"conf_0.25_minus_0|trace={trace}|{metric}"] = {
                **mean_ci(diffs),
                "mean": round(float(sum(diffs) / len(diffs)), 6) if diffs else float("nan"),
            }
    return {
        "grid": grid,
        "threshold": threshold,
        "paired": paired,
        "meta": {
            "trace_weights": list(TRACE_WEIGHTS),
            "confirmation_weights": list(CONFIRMATION_WEIGHTS),
            "context_weight": CONTEXT_WEIGHT,
            "n_runs": len(rows),
            "embedding_backend": rows[0].get("embedding_backend", "hash") if rows else "hash",
        },
    }

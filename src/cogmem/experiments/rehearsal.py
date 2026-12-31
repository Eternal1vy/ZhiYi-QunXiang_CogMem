"""Explicit rehearsal-dose experiment with retrieval-only probes.

The dense/sparse comparison changed *how often* the target could be re-retrieved
as a side effect of ordinary days.  This experiment instead sets the dose
directly: 0, 1, 3 or 9 controlled reactivations between encoding and the final
probe.  Automatic retrieval practice is disabled, and the final cue is a pure
retrieval probe (no generation, no SDE recall step, no encoding).

That makes the question clean:

    does adding controlled pulses move the target's rank/margin when
    affect and generation cannot feed back?
"""

from __future__ import annotations

from typing import Any

from ..embeddings import Embedder
from ..personas import make_profile
from .conditions import BY_NAME
from .flashback import run_scenario
from .robustness_scenarios import TEMPLATES, build_scenario

DEFAULT_TEMPLATES: tuple[str, ...] = ("workplace", "academic")
DEFAULT_DELAYS: tuple[int, ...] = (30, 90, 180)
DEFAULT_DOSES: tuple[int, ...] = (0, 1, 3, 9)
DEFAULT_CONDITIONS: tuple[str, ...] = (
    "full",
    "baseline_rag",
    "no_confirmation",
    "exponential",
)


def _review_days(cue_day: int, dose: int) -> tuple[int, ...]:
    if dose <= 0:
        return ()
    start, end = 2, max(3, cue_day - 4)
    if dose == 1:
        return (max(start, (start + end) // 2),)
    step = (end - start) / (dose - 1)
    return tuple(sorted({round(start + i * step) for i in range(dose)}))


def run_rehearsal(
    *,
    seeds: int = 10,
    cue_days: tuple[int, ...] = DEFAULT_DELAYS,
    doses: tuple[int, ...] = DEFAULT_DOSES,
    template_names: tuple[str, ...] = DEFAULT_TEMPLATES,
    condition_names: tuple[str, ...] = DEFAULT_CONDITIONS,
    profile_names: tuple[str, ...] = ("neurotic",),
    embedder: Embedder | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for profile_name in profile_names:
        profile = make_profile(profile_name)
        for template_name in template_names:
            template = TEMPLATES[template_name]
            for cue_day in cue_days:
                scenario = build_scenario(template, cue_day=cue_day)
                for dose in doses:
                    days = _review_days(cue_day, dose)
                    for condition_name in condition_names:
                        if condition_name not in BY_NAME:
                            raise KeyError(f"unknown condition: {condition_name}")
                        for seed in range(seeds):
                            for cue_kind in ("flashback", "control"):
                                rows.append(
                                    run_scenario(
                                        condition_name,
                                        profile,
                                        scenario,
                                        seed=seed,
                                        cue_kind=cue_kind,
                                        rehearsal_days=days,
                                        auto_consolidate=False,
                                        retrieval_only=True,
                                        embedder=embedder,
                                    )
                                )
    return rows

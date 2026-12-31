"""Run the single-agent robustness grid across content, delay and condition."""

from __future__ import annotations

from typing import Any

from ..embeddings import Embedder
from ..personas import make_profile
from .conditions import BY_NAME
from .flashback import run_scenario
from .robustness_scenarios import TEMPLATES, build_scenario

DEFAULT_CONDITIONS: tuple[str, ...] = (
    "full",
    "baseline_rag",
    "no_confirmation",
    "no_flashback",
    "exponential",
)
DEFAULT_TEMPLATES: tuple[str, ...] = ("workplace", "friendship", "academic")
DEFAULT_DELAYS: tuple[int, ...] = (12, 30, 90)


def run_robustness(
    *,
    seeds: int = 12,
    cue_days: tuple[int, ...] = DEFAULT_DELAYS,
    template_names: tuple[str, ...] = DEFAULT_TEMPLATES,
    condition_names: tuple[str, ...] = DEFAULT_CONDITIONS,
    profile_names: tuple[str, ...] = ("neurotic",),
    silent_fillers: bool = False,
    embedder: Embedder | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for profile_name in profile_names:
        profile = make_profile(profile_name)
        for template_name in template_names:
            template = TEMPLATES[template_name]
            for cue_day in cue_days:
                scenario = build_scenario(
                    template,
                    cue_day=cue_day,
                    silent_fillers=silent_fillers,
                )
                for condition_name in condition_names:
                    # Fail early if a typo would silently create an empty cell.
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
                                    embedder=embedder,
                                )
                            )
    return rows

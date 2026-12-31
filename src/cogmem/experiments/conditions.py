"""Declarative experimental conditions.

Every ablation is a config override plus an on/off switch; no mechanism checks a
condition name at runtime.  That keeps the causal claim ("removing term X changes
metric Y") honest.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..config import AffectConfig, RetrievalConfig, TraceConfig
from ..personas import PersonaProfile


@dataclass(frozen=True)
class Condition:
    name: str
    description: str
    enable_affect: bool = True
    enable_schema: bool = True
    enable_noise: bool = True
    affect_overrides: dict[str, float] = field(default_factory=dict)
    retrieval_overrides: dict[str, float] = field(default_factory=dict)
    trace_overrides: dict[str, object] = field(default_factory=dict)

    def retrieval(self, profile: PersonaProfile) -> RetrievalConfig:
        return profile.retrieval.model_copy(update=self.retrieval_overrides)

    def affect(self, profile: PersonaProfile) -> AffectConfig:
        return profile.affect.model_copy(update=self.affect_overrides)

    def trace(self, base: TraceConfig) -> TraceConfig:
        return base.model_copy(update=self.trace_overrides)


CONDITIONS: tuple[Condition, ...] = (
    Condition(
        "full",
        "power-law trace + pulses + V-A-U noise + confirmation + context",
    ),
    Condition(
        "no_sde_noise",
        "same system, diffusion Sigma(z) set to zero",
        enable_noise=False,
    ),
    Condition(
        "no_confirmation",
        "unified score with lambda_3 = 0",
        retrieval_overrides={"lambda_confirmation": 0.0},
    ),
    Condition(
        "no_flashback",
        "power law retained, pulse gains set to zero",
        trace_overrides={"pulse_gain": 0.0, "pulse_difficulty_gain": 0.0},
    ),
    Condition(
        "exponential",
        "biexponential/power law replaced by exp(-age/tau)",
        trace_overrides={"mode": "exponential"},
    ),
    Condition(
        "baseline_rag",
        "cosine-only retrieval, no affect, no schema, no pulses",
        enable_affect=False,
        enable_schema=False,
        enable_noise=False,
        retrieval_overrides={
            "w_relevance": 1.0,
            "lambda_trace": 0.0,
            "lambda_context": 0.0,
            "lambda_confirmation": 0.0,
            "lambda_unfinished": 0.0,
            "mmr_lambda": 1.0,
        },
    ),
)

BY_NAME: dict[str, Condition] = {c.name: c for c in CONDITIONS}

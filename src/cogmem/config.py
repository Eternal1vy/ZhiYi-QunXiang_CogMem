"""Typed configuration with TOML overrides.

Every psychological coefficient lives in one typed object.  This is what makes
ablations honest: a condition is a declarative override (``lambda_confirmation =
0``), not an if-branch hidden inside the agent.
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TraceConfig(_Section):
    """Track A: power-law trace + re-activation pulses."""

    mode: Literal["power_law", "exponential"] = "power_law"
    t0_days: float = Field(1.0, gt=0.0)
    gamma_base: float = Field(0.42, gt=0.0, le=2.0)
    gamma_negativity: float = Field(0.18, ge=0.0, le=0.8)
    gamma_arousal: float = Field(0.08, ge=0.0, le=0.5)
    min_gamma: float = Field(0.10, gt=0.0)
    max_gamma: float = Field(1.20, gt=0.0)
    exponential_tau_days: float = Field(6.0, gt=0.0)

    importance_base: float = Field(0.18, ge=0.0, le=1.0)
    pe_gain: float = Field(0.55, ge=0.0)
    arousal_beta: float = Field(0.65, ge=0.0)
    negativity_bonus: float = Field(0.15, ge=0.0)
    peak_end_gain: float = Field(0.12, ge=0.0)

    pulse_tau_days: float = Field(2.5, gt=0.0)
    pulse_gain: float = Field(0.18, ge=0.0)
    pulse_difficulty_gain: float = Field(0.42, ge=0.0)
    max_strength: float = Field(1.80, gt=0.0)

    low_weight: float = Field(0.12, ge=0.0, le=1.0)
    high_weight: float = Field(0.22, ge=0.0, le=1.0)
    sleep_patience: int = Field(2, ge=1)
    compress_after_days: float = Field(180.0, gt=0.0)

    def model_post_init(self, __context: Any) -> None:
        if self.high_weight <= self.low_weight:
            raise ValueError("high_weight must be > low_weight (hysteresis)")
        if self.min_gamma > self.max_gamma:
            raise ValueError("min_gamma must be <= max_gamma")


class RetrievalConfig(_Section):
    """The unified score; names mirror the paper's lambda_1 ... lambda_4."""

    w_relevance: float = 2.20
    lambda_trace: float = Field(0.30, ge=0.0)
    lambda_context: float = Field(0.30, ge=0.0)
    lambda_confirmation: float = Field(0.25, ge=0.0)
    lambda_unfinished: float = Field(0.15, ge=0.0)
    candidate_k: int = Field(40, ge=1)
    top_k: int = Field(6, ge=1)
    mmr_lambda: float = Field(0.86, ge=0.0, le=1.0)
    context_affect_weight: float = Field(0.72, ge=0.0, le=1.0)
    context_scene_weight: float = Field(0.28, ge=0.0, le=1.0)
    dormant_penalty: float = Field(0.20, ge=0.0)
    compressed_penalty: float = Field(0.08, ge=0.0)


class AffectConfig(_Section):
    """Track C: V-A-U stochastic differential equation.

    All rates are per simulated day.  The drift is a bounded mean-reverting
    system; the diffusion is state dependent, so uncertainty amplifies the
    noise (the ``焦虑时患得患失`` effect) instead of adding flat jitter.
    """

    v_baseline: float = Field(0.05, ge=-1.0, le=1.0)
    a_baseline: float = Field(0.30, ge=0.0, le=1.0)
    u_baseline: float = Field(0.35, ge=0.0, le=1.0)

    lambda_v: float = Field(1.20, gt=0.0)
    lambda_a: float = Field(1.60, gt=0.0)
    lambda_u: float = Field(1.45, gt=0.0)

    beta_va: float = Field(0.28, ge=0.0)      # arousal -> valence
    beta_vu: float = Field(0.22, ge=0.0)      # uncertainty -> valence
    beta_av: float = Field(0.42, ge=0.0)      # |valence deviation| -> arousal
    beta_au: float = Field(0.34, ge=0.0)      # uncertainty -> arousal
    beta_uv: float = Field(0.36, ge=0.0)      # |valence deviation| -> uncertainty
    beta_ua: float = Field(0.28, ge=0.0)      # arousal -> uncertainty

    sigma_v: float = Field(0.055, ge=0.0)
    sigma_a: float = Field(0.050, ge=0.0)
    sigma_u: float = Field(0.065, ge=0.0)
    noise_v_u: float = Field(0.90, ge=0.0)
    noise_a_u: float = Field(0.55, ge=0.0)
    noise_u_a: float = Field(0.55, ge=0.0)

    appraisal_gain: float = Field(1.05, ge=0.0)
    recall_gain: float = Field(0.55, ge=0.0)
    event_dt_days: float = Field(0.55, gt=0.0)
    recall_dt_days: float = Field(0.20, gt=0.0)
    tick_dt_days: float = Field(1.0, gt=0.0)

    temperature_base: float = Field(0.62, ge=0.0)
    temperature_arousal: float = Field(0.22, ge=0.0)
    temperature_uncertainty: float = Field(0.20, ge=0.0)
    temperature_noise: float = Field(0.12, ge=0.0)
    temperature_min: float = Field(0.10, ge=0.0)
    temperature_max: float = Field(1.30, gt=0.0)


class SchemaConfig(_Section):
    """Track B: precision-gated Bayesian-ish belief update + belief graph."""

    enabled: bool = True
    eta: float = Field(0.55, ge=0.0, le=1.0)
    z_to_b_weight: float = Field(0.45, ge=0.0, le=1.0)
    theta0: float = Field(0.32, ge=0.0, le=1.0)
    theta_min: float = Field(0.10, ge=0.0, le=1.0)
    sensitization: float = Field(0.18, ge=0.0)
    conflict_patience: int = Field(2, ge=1)
    accommodation_boost: float = Field(0.55, ge=0.0, le=1.0)
    confidence_gain: float = Field(0.30, ge=0.0, le=1.0)
    confidence_loss: float = Field(0.55, ge=0.0, le=1.0)
    plasticity_gain: float = Field(0.25, ge=0.0, le=1.0)
    min_evidence: float = Field(0.12, ge=0.0, le=1.0)
    reflection_importance_base: float = Field(0.55, ge=0.0, le=1.0)

    graph_lr: float = Field(0.20, ge=0.0, le=1.0)
    graph_edge_decay: float = Field(0.92, ge=0.0, le=1.0)
    graph_prune: float = Field(0.10, ge=0.0, le=1.0)

    def model_post_init(self, __context: Any) -> None:
        if self.theta_min > self.theta0:
            raise ValueError("theta_min must be <= theta0")


class PeakEndConfig(_Section):
    lambda_peak: float = Field(0.55, ge=0.0, le=1.0)
    end_window: int = Field(3, ge=1, le=12)
    end_decay: float = Field(0.80, gt=0.0)
    w_peak: float = 2.2
    w_end: float = 1.8
    w_self_relevance: float = 1.0
    w_surprise: float = 0.8
    w_valence: float = 0.3
    bias: float = -2.8


class AgentConfig(_Section):
    system2_u: float = Field(0.70, ge=0.0, le=1.0)
    system2_a: float = Field(0.78, ge=0.0, le=1.0)
    system2_pe: float = Field(0.55, ge=0.0, le=1.0)
    system2_cooldown_turns: int = Field(2, ge=0)
    system2_revaluation_days: float = Field(1.0, gt=0.0)
    revaluation_gain: float = Field(0.45, ge=0.0)
    r_to_b_confidence_gain: float = Field(0.0, ge=0.0, le=1.0)


class AppConfig(_Section):
    seed: int = 7
    db_path: str = "runs/cogmem.db"
    embed_dim: int = Field(384, ge=16)
    trace: TraceConfig = Field(default_factory=TraceConfig)
    retrieval: RetrievalConfig = Field(default_factory=RetrievalConfig)
    affect: AffectConfig = Field(default_factory=AffectConfig)
    schema_cfg: SchemaConfig = Field(default_factory=SchemaConfig)
    peak_end: PeakEndConfig = Field(default_factory=PeakEndConfig)
    agent: AgentConfig = Field(default_factory=AgentConfig)


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load_config(path: str | Path | None = None) -> AppConfig:
    """Load defaults, then merge an optional TOML file over them.

    A path may also come from ``COGMEM_CONFIG``.  A missing file means defaults.
    """

    if path is None:
        path = os.getenv("COGMEM_CONFIG")
    base = AppConfig().model_dump()
    if path is not None:
        p = Path(path)
        if p.exists():
            with p.open("rb") as fh:
                data = tomllib.load(fh)
            # The public TOML section is [schema]; the Python attribute is
            # schema_cfg to avoid shadowing BaseModel.schema.
            if "schema" in data and "schema_cfg" not in data:
                data["schema_cfg"] = data.pop("schema")
            base = _deep_merge(base, data)
    return AppConfig.model_validate(base)

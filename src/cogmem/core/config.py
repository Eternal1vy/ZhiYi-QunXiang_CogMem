"""Simplified, core-only configuration.

The full ``AppConfig`` still exists for backwards compatibility and for
experiments.  ``CoreConfig`` deliberately exposes only the mechanisms that are
part of the proposed core:

    M  power-law trace + pulse + importance
    Z  V-A-U mean-reverting SDE (no beta cross-terms, no temperature noise)
    B  precision-gated belief update (no conflict sensitisation / graph)
    R  semantic + trace + context + confirmation + unfinished

Optional mechanisms are set to neutral values in ``to_app_config``.  This is
what makes "core" a stable base for other people's plugins: they can replace
components without inheriting the full 90-field experimental configuration.
"""

from __future__ import annotations

import hashlib
import json

from pydantic import BaseModel, ConfigDict, Field

from ..config import (
    AffectConfig,
    AgentConfig,
    AppConfig,
    PeakEndConfig,
    RetrievalConfig,
    SchemaConfig,
    TraceConfig,
)


class CoreConfig(BaseModel):
    """50 parameters: enough to run the core, not the optional modules."""

    model_config = ConfigDict(extra="forbid")

    # ---- Track A: memory -------------------------------------------------
    t0_days: float = Field(1.0, gt=0.0)
    gamma_base: float = Field(0.42, gt=0.0, le=2.0)
    gamma_negativity: float = Field(0.18, ge=0.0, le=0.8)
    min_gamma: float = Field(0.10, gt=0.0)
    max_gamma: float = Field(1.20, gt=0.0)

    importance_base: float = Field(0.18, ge=0.0, le=1.0)
    pe_gain: float = Field(0.55, ge=0.0)
    arousal_beta: float = Field(0.65, ge=0.0)
    negativity_bonus: float = Field(0.15, ge=0.0)

    pulse_tau_days: float = Field(2.5, gt=0.0)
    pulse_gain: float = Field(0.18, ge=0.0)
    pulse_difficulty_gain: float = Field(0.42, ge=0.0)
    max_strength: float = Field(1.80, gt=0.0)

    # ---- R: retrieval ----------------------------------------------------
    w_relevance: float = Field(2.20, ge=0.0)
    lambda_trace: float = Field(0.30, ge=0.0)
    lambda_context: float = Field(0.30, ge=0.0)
    lambda_confirmation: float = Field(0.25, ge=0.0)
    lambda_unfinished: float = Field(0.15, ge=0.0)
    top_k: int = Field(6, ge=1)
    mmr_lambda: float = Field(0.86, ge=0.0, le=1.0)

    # ---- Track C: affect -------------------------------------------------
    v_baseline: float = Field(0.05, ge=-1.0, le=1.0)
    a_baseline: float = Field(0.30, ge=0.0, le=1.0)
    u_baseline: float = Field(0.35, ge=0.0, le=1.0)

    lambda_v: float = Field(1.20, gt=0.0)
    lambda_a: float = Field(1.60, gt=0.0)
    lambda_u: float = Field(1.45, gt=0.0)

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

    # ---- Track B: belief -------------------------------------------------
    eta: float = Field(0.55, ge=0.0, le=1.0)
    theta0: float = Field(0.32, ge=0.0, le=1.0)
    theta_min: float = Field(0.10, ge=0.0, le=1.0)
    confidence_gain: float = Field(0.30, ge=0.0, le=1.0)
    confidence_loss: float = Field(0.55, ge=0.0, le=1.0)
    min_evidence: float = Field(0.12, ge=0.0, le=1.0)

    def resolved_config_hash(self) -> str:
        """Hash of the *resolved* full AppConfig, not just the 46 fields.

        This deliberately changes if any hidden default in AppConfig moves.
        """

        payload = self.to_app_config().model_dump(mode="json")
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()

    def to_app_config(self) -> AppConfig:
        """Expand the core config into the full config expected by the agent.

        Optional mechanisms are intentionally neutralised:
        - beta cross-terms = 0
        - peak-end gain = 0
        - conflict sensitisation / accommodation = off
        - temperature-noise term = 0
        """

        trace = TraceConfig(
            mode="power_law",
            t0_days=self.t0_days,
            gamma_base=self.gamma_base,
            gamma_negativity=self.gamma_negativity,
            gamma_arousal=0.0,
            min_gamma=self.min_gamma,
            max_gamma=self.max_gamma,
            exponential_tau_days=6.0,
            importance_base=self.importance_base,
            pe_gain=self.pe_gain,
            arousal_beta=self.arousal_beta,
            negativity_bonus=self.negativity_bonus,
            peak_end_gain=0.0,
            pulse_tau_days=self.pulse_tau_days,
            pulse_gain=self.pulse_gain,
            pulse_difficulty_gain=self.pulse_difficulty_gain,
            max_strength=self.max_strength,
            low_weight=0.12,
            high_weight=0.22,
            sleep_patience=2,
            compress_after_days=180.0,
        )

        retrieval = RetrievalConfig(
            w_relevance=self.w_relevance,
            lambda_trace=self.lambda_trace,
            lambda_context=self.lambda_context,
            lambda_confirmation=self.lambda_confirmation,
            lambda_unfinished=self.lambda_unfinished,
            context_affect_weight=0.72,
            context_scene_weight=0.28,
            candidate_k=40,
            top_k=self.top_k,
            mmr_lambda=self.mmr_lambda,
            dormant_penalty=0.20,
            compressed_penalty=0.08,
        )

        affect = AffectConfig(
            v_baseline=self.v_baseline,
            a_baseline=self.a_baseline,
            u_baseline=self.u_baseline,
            lambda_v=self.lambda_v,
            lambda_a=self.lambda_a,
            lambda_u=self.lambda_u,
            beta_va=0.0,
            beta_vu=0.0,
            beta_av=0.0,
            beta_au=0.0,
            beta_uv=0.0,
            beta_ua=0.0,
            sigma_v=self.sigma_v,
            sigma_a=self.sigma_a,
            sigma_u=self.sigma_u,
            noise_v_u=self.noise_v_u,
            noise_a_u=self.noise_a_u,
            noise_u_a=self.noise_u_a,
            appraisal_gain=self.appraisal_gain,
            recall_gain=self.recall_gain,
            event_dt_days=self.event_dt_days,
            recall_dt_days=self.recall_dt_days,
            tick_dt_days=self.tick_dt_days,
            temperature_base=self.temperature_base,
            temperature_arousal=self.temperature_arousal,
            temperature_uncertainty=self.temperature_uncertainty,
            temperature_noise=0.0,
            temperature_min=0.10,
            temperature_max=1.30,
        )

        schema = SchemaConfig(
            enabled=True,
            eta=self.eta,
            z_to_b_weight=0.45,
            theta0=self.theta0,
            theta_min=self.theta_min,
            sensitization=0.0,
            conflict_patience=999,
            accommodation_boost=0.0,
            confidence_gain=self.confidence_gain,
            confidence_loss=self.confidence_loss,
            plasticity_gain=0.25,
            min_evidence=self.min_evidence,
            reflection_importance_base=0.55,
            graph_lr=0.0,
            graph_edge_decay=1.0,
            graph_prune=0.0,
        )

        return AppConfig(
            seed=7,
            db_path=":memory:",
            embed_dim=384,
            trace=trace,
            retrieval=retrieval,
            affect=affect,
            schema_cfg=schema,
            peak_end=PeakEndConfig(),
            agent=AgentConfig(),
        )

"""Experiment-only switches.

These are deliberately outside ``CoreConfig``: they are used to run
counterfactual/ablation studies, not part of the minimal core model.  Keeping
them here lets the core parameter count stay at 46 without deleting the
mechanism.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ExperimentConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    context_affect_weight: float = Field(0.72, ge=0.0, le=1.0)
    context_scene_weight: float = Field(0.28, ge=0.0, le=1.0)
    z_to_b_weight: float = Field(0.45, ge=0.0, le=1.0)
    b_to_z_weight: float = Field(0.35, ge=0.0, le=1.0)

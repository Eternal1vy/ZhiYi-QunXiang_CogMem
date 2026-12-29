"""Track C -- the V-A-U stochastic affective system.

The continuous state is ``z = (V, A, U)``.  We integrate

    dz = F(z, b, Read(M, z)) dt + Sigma(z) dW

with Euler-Maruyama.  ``F`` is a bounded mean-reverting appraisal field,
``Read(M, z)`` is the affect of the memories retrieved under the current mood,
and ``Sigma(z)`` grows with uncertainty (and, for A/U, with arousal).  The
diffusion is therefore not decorative noise: it is the mechanism behind
"焦虑时更患得患失" and behind across-seed individual differences.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..config import AffectConfig
from ..types import Affect


def _clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(x)))


@dataclass(frozen=True)
class SDEStats:
    drift: tuple[float, float, float]
    diffusion: tuple[float, float, float]
    temperature: float


class AffectSDE:
    """A small, auditable Euler-Maruyama integrator for V-A-U."""

    def __init__(self, cfg: AffectConfig, *, seed: int = 7, noise: bool = True) -> None:
        self.cfg = cfg
        self.rng = np.random.default_rng(seed)
        self.noise_enabled = noise

    # ------------------------------------------------------------------ drift
    def drift(
        self,
        z: Affect,
        *,
        appraisal: Affect | None = None,
        recall: Affect | None = None,
    ) -> np.ndarray:
        c = self.cfg
        v, a, u = z.valence, z.arousal, z.uncertainty
        dv = (
            c.lambda_v * (c.v_baseline - v)
            - c.beta_va * (a - c.a_baseline)
            - c.beta_vu * (u - c.u_baseline)
        )
        da = (
            c.lambda_a * (c.a_baseline - a)
            + c.beta_av * abs(v - c.v_baseline)
            + c.beta_au * (u - c.u_baseline)
        )
        du = (
            c.lambda_u * (c.u_baseline - u)
            + c.beta_uv * abs(v - c.v_baseline)
            + c.beta_ua * (a - c.a_baseline)
        )
        if appraisal is not None:
            dv += c.appraisal_gain * (appraisal.valence - v)
            da += c.appraisal_gain * (appraisal.arousal - a)
            du += c.appraisal_gain * (appraisal.uncertainty - u)
        if recall is not None:
            # A remembered event pulls the current state toward its felt affect;
            # this is the fast path by which a flashback becomes a mood shift.
            dv += c.recall_gain * (recall.valence - v)
            da += c.recall_gain * (recall.arousal - a)
            du += c.recall_gain * 0.60 * (recall.uncertainty - u)
        return np.array([dv, da, du], dtype=float)

    # -------------------------------------------------------------- diffusion
    def noise_scale(self, z: Affect) -> np.ndarray:
        """State-dependent Sigma(z) diagonal; zero when noise is ablated."""

        c = self.cfg
        if not self.noise_enabled:
            return np.zeros(3, dtype=float)
        v_shape = 0.20 + 0.80 * math.sqrt(max(0.0, 1.0 - z.valence * z.valence))
        a_shape = 0.20 + 0.80 * math.sqrt(max(0.0, z.arousal * (1.0 - z.arousal)))
        u_shape = 0.20 + 0.80 * math.sqrt(max(0.0, z.uncertainty * (1.0 - z.uncertainty)))
        return np.array(
            [
                c.sigma_v * (1.0 + c.noise_v_u * z.uncertainty) * v_shape,
                c.sigma_a * (1.0 + c.noise_a_u * z.uncertainty) * a_shape,
                c.sigma_u * (1.0 + c.noise_u_a * z.arousal) * u_shape,
            ],
            dtype=float,
        )

    # ------------------------------------------------------------------- step
    def step(
        self,
        z: Affect,
        *,
        dt_days: float = 1.0,
        appraisal: Affect | None = None,
        recall: Affect | None = None,
        noise: bool | None = None,
    ) -> Affect:
        if dt_days <= 0:
            raise ValueError("dt_days must be positive")
        drift = self.drift(z, appraisal=appraisal, recall=recall)
        use_noise = self.noise_enabled if noise is None else noise
        if use_noise:
            diffusion = self.noise_scale(z)
            d_w = self.rng.normal(0.0, math.sqrt(dt_days), size=3)
            increment = diffusion * d_w
        else:
            increment = np.zeros(3, dtype=float)
        new = np.asarray(z.as_vector(), dtype=float) + drift * dt_days + increment
        return Affect(
            valence=_clip(new[0], -1.0, 1.0),
            arousal=_clip(new[1], 0.0, 1.0),
            uncertainty=_clip(new[2], 0.0, 1.0),
        )

    def stats(self, z: Affect) -> SDEStats:
        return SDEStats(
            drift=tuple(float(x) for x in self.drift(z)),
            diffusion=tuple(float(x) for x in self.noise_scale(z)),
            temperature=self.temperature(z),
        )

    # ---------------------------------------------------------------- readout
    def temperature(self, z: Affect) -> float:
        """Map affective state to a *bounded* generation temperature.

        This is a heuristic readout, not a psychological law.  It is kept in one
        place so it can be ablated or replaced by a calibration study.
        """

        c = self.cfg
        sigma = float(np.mean(self.noise_scale(z)))
        reference = max((c.sigma_v + c.sigma_a + c.sigma_u) / 3.0, 1e-9)
        noise_ratio = sigma / reference
        value = (
            c.temperature_base
            + c.temperature_arousal * (z.arousal - c.a_baseline)
            + c.temperature_uncertainty * (z.uncertainty - c.u_baseline)
            + c.temperature_noise * (noise_ratio - 1.0)
        )
        return _clip(value, c.temperature_min, c.temperature_max)

    def neutral(self) -> Affect:
        return Affect(
            valence=self.cfg.v_baseline,
            arousal=self.cfg.a_baseline,
            uncertainty=self.cfg.u_baseline,
        )

    def appraisal_from(self, observed: Affect, prediction_error: float) -> Affect:
        """Fuse an observed event with its prediction error into an impulse."""

        return Affect(
            valence=_clip(observed.valence, -1.0, 1.0),
            arousal=_clip(observed.arousal, 0.0, 1.0),
            uncertainty=_clip(0.55 * observed.uncertainty + 0.45 * prediction_error, 0.0, 1.0),
        )

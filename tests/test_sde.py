from __future__ import annotations

import unittest

import numpy as np

from cogmem.affect import AffectSDE
from cogmem.config import AffectConfig
from cogmem.types import Affect


class SDETests(unittest.TestCase):
    def test_bounds_over_long_simulation(self):
        sde = AffectSDE(AffectConfig(sigma_v=0.5, sigma_a=0.5, sigma_u=0.5), seed=3)
        z = Affect(valence=0.0, arousal=0.5, uncertainty=0.5)
        for _ in range(500):
            z = sde.step(z, dt_days=0.2)
            self.assertGreaterEqual(z.valence, -1.0)
            self.assertLessEqual(z.valence, 1.0)
            self.assertGreaterEqual(z.arousal, 0.0)
            self.assertLessEqual(z.arousal, 1.0)
            self.assertGreaterEqual(z.uncertainty, 0.0)
            self.assertLessEqual(z.uncertainty, 1.0)

    def test_zero_noise_is_deterministic(self):
        cfg = AffectConfig()
        a = AffectSDE(cfg, seed=1, noise=False)
        b = AffectSDE(cfg, seed=2, noise=False)
        z = Affect(valence=-0.2, arousal=0.4, uncertainty=0.6)
        for _ in range(20):
            za = a.step(z, dt_days=0.3)
            zb = b.step(z, dt_days=0.3)
            self.assertEqual(za, zb)
            z = za

    def test_noise_scales_with_uncertainty(self):
        sde = AffectSDE(AffectConfig(), seed=1)
        low = sde.noise_scale(Affect(valence=0.0, arousal=0.3, uncertainty=0.1))
        high = sde.noise_scale(Affect(valence=0.0, arousal=0.3, uncertainty=0.9))
        self.assertGreater(high[0], low[0])
        self.assertGreater(high[1], low[1])

    def test_arousal_lowers_valence_when_beta_va_positive(self):
        cfg = AffectConfig(beta_va=1.0, beta_vu=0.0)
        sde = AffectSDE(cfg, seed=1, noise=False)
        z = Affect(valence=0.0, arousal=0.9, uncertainty=0.3)
        drift = sde.drift(z)
        self.assertLess(drift[0], 0.0)

    def test_temperature_tracks_affect(self):
        sde = AffectSDE(AffectConfig(), seed=1)
        calm = sde.temperature(Affect(valence=0.4, arousal=0.15, uncertainty=0.15))
        anxious = sde.temperature(Affect(valence=-0.4, arousal=0.9, uncertainty=0.9))
        self.assertGreater(anxious, calm)

    def test_same_seed_reproduces_path(self):
        cfg = AffectConfig()
        a = AffectSDE(cfg, seed=42)
        b = AffectSDE(cfg, seed=42)
        z = Affect(valence=0.0, arousal=0.3, uncertainty=0.4)
        for _ in range(10):
            z = a.step(z, dt_days=0.2)
        z2 = Affect(valence=0.0, arousal=0.3, uncertainty=0.4)
        for _ in range(10):
            z2 = b.step(z2, dt_days=0.2)
        self.assertAlmostEqual(z.valence, z2.valence, places=9)
        self.assertAlmostEqual(z.arousal, z2.arousal, places=9)


if __name__ == "__main__":
    unittest.main()

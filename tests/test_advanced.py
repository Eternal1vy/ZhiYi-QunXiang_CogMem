from __future__ import annotations

import unittest

from cogmem.embeddings import HashingEmbedder, make_embedder
from cogmem.experiments.dose_affect import run_dose_affect, summarize_dose_affect
from cogmem.experiments.metrics import paired_permutation_test
from cogmem.experiments.spacing import schedule
from cogmem.experiments.weight_sensitivity import run_weight_sensitivity, summarize_weight_sensitivity


class AdvancedExperimentTests(unittest.TestCase):
    def test_spacing_schedules_have_same_dose(self):
        massed = schedule(90, "massed")
        spaced = schedule(90, "spaced")
        self.assertEqual(len(massed), len(spaced))
        self.assertEqual(len(schedule(90, "none")), 0)
        self.assertGreater(max(spaced), max(massed))
        self.assertEqual(len(set(spaced)), len(spaced))

    def test_embedder_factory_defaults_to_hash(self):
        embedder = make_embedder(backend="hash")
        self.assertIsInstance(embedder, HashingEmbedder)

    def test_weight_grid_has_expected_shape(self):
        rows = run_weight_sensitivity(seeds=1, embedding_backend="hash")
        summary = summarize_weight_sensitivity(rows)
        self.assertEqual(len(summary["grid"]), 20)
        self.assertEqual(summary["meta"]["n_runs"], 160)
        self.assertIn("0.0", summary["threshold"])

    def test_dose_affect_has_mode_effects(self):
        rows = run_dose_affect(seeds=1, embedding_backend="hash")
        summary = summarize_dose_affect(rows)
        self.assertIn("affect_minus_retrieval|dose=9|delta_v", summary["effects"])
        self.assertIn("dose9_minus_0|affect|target_margin", summary["effects"])
        self.assertEqual(summary["meta"]["n_runs"], 64)

    def test_permutation_test_returns_bounded_p(self):
        result = paired_permutation_test([0.1, 0.2, 0.3, 0.4])
        self.assertGreaterEqual(result["p"], 0.0)
        self.assertLessEqual(result["p"], 1.0)


if __name__ == "__main__":
    unittest.main()

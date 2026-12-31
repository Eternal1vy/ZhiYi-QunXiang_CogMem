from __future__ import annotations

import unittest

from cogmem.experiments.metrics import holm_bonferroni, paired_permutation_test
from cogmem.experiments.robustness import run_robustness
from cogmem.experiments.robustness_analysis import summarize_robustness
from cogmem.experiments.robustness_scenarios import TEMPLATES, build_scenario
from cogmem.experiments.flashback import run_scenario
from cogmem.personas import make_profile


class RobustnessTests(unittest.TestCase):
    def test_scenario_builder_keeps_target_first_and_cue_last(self):
        scenario = build_scenario(TEMPLATES["workplace"], cue_day=30)
        self.assertEqual(scenario.history[0].offset_days, 1)
        self.assertEqual(scenario.cue.offset_days, 30)
        self.assertLess(scenario.history[-1].offset_days, scenario.cue.offset_days)
        self.assertEqual(scenario.target_index, 0)

    def test_sparse_mode_marks_mundane_days_silent(self):
        scenario = build_scenario(
            TEMPLATES["academic"],
            cue_day=30,
            silent_fillers=True,
        )
        silent = [event for event in scenario.history if event.silent]
        self.assertGreater(len(silent), 0)
        self.assertFalse(scenario.history[0].silent)

    def test_sparse_run_suppresses_rehearsal_pulses(self):
        profile = make_profile("neurotic")
        dense = run_scenario(
            "full",
            profile,
            build_scenario(TEMPLATES["workplace"], cue_day=30),
            seed=2,
        )
        sparse = run_scenario(
            "full",
            profile,
            build_scenario(TEMPLATES["workplace"], cue_day=30, silent_fillers=True),
            seed=2,
        )
        self.assertEqual(dense["memory_mode"], "dense")
        self.assertEqual(sparse["memory_mode"], "sparse")
        self.assertLessEqual(sparse["target_selections"], dense["target_selections"])
        self.assertLessEqual(sparse["target_strength"], dense["target_strength"])

    def test_paired_permutation_and_holm(self):
        result = paired_permutation_test([1.0, 1.2, 0.9, 1.1, 1.3, 0.8])
        self.assertGreater(result["mean"], 0.0)
        self.assertLess(result["p"], 0.1)
        adjusted = holm_bonferroni({"a": 0.01, "b": 0.04, "c": 0.03})
        self.assertGreaterEqual(adjusted["a"], 0.01)
        self.assertLessEqual(adjusted["a"], adjusted["b"])

    def test_robustness_summary_has_effect_rows(self):
        rows = run_robustness(
            seeds=2,
            cue_days=(12,),
            template_names=("workplace",),
            condition_names=("full", "baseline_rag", "no_confirmation", "exponential"),
            profile_names=("neurotic",),
        )
        summary = summarize_robustness(rows)
        self.assertIn("workplace|12|full|flashback", summary["cells"])
        self.assertIn("overall", summary)
        self.assertIn("full_vs_baseline_rag|target_margin", summary["overall"])
        self.assertEqual(summary["meta"]["n_runs"], 16)


if __name__ == "__main__":
    unittest.main()

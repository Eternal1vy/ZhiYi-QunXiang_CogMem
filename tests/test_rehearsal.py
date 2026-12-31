from __future__ import annotations

import unittest

from cogmem.experiments.rehearsal import _review_days, run_rehearsal
from cogmem.experiments.rehearsal_analysis import summarize_rehearsal
from cogmem.experiments.robustness_scenarios import TEMPLATES, build_scenario
from cogmem.experiments.flashback import run_scenario
from cogmem.personas import make_profile


class RehearsalTests(unittest.TestCase):
    def test_review_days_are_monotonic_and_bounded(self):
        days = _review_days(90, 9)
        self.assertEqual(len(days), 9)
        self.assertEqual(days, tuple(sorted(days)))
        self.assertGreater(days[0], 1)
        self.assertLess(days[-1], 90)

    def test_retrieval_only_has_no_affect_delta(self):
        profile = make_profile("neurotic")
        row = run_scenario(
            "full",
            profile,
            build_scenario(TEMPLATES["workplace"], cue_day=30),
            seed=1,
            rehearsal_days=(5, 10),
            auto_consolidate=False,
            retrieval_only=True,
        )
        self.assertEqual(row["retrieval_only"], 1.0)
        self.assertEqual(row["delta_v"], 0.0)
        self.assertEqual(row["target_pulses"], 2.0)
        self.assertEqual(row["rehearsal_dose"], 2.0)

    def test_more_dose_increases_strength(self):
        profile = make_profile("neurotic")
        scenario = build_scenario(TEMPLATES["academic"], cue_day=90)
        low = run_scenario(
            "full",
            profile,
            scenario,
            seed=2,
            rehearsal_days=(),
            auto_consolidate=False,
            retrieval_only=True,
        )
        high = run_scenario(
            "full",
            profile,
            scenario,
            seed=2,
            rehearsal_days=(10, 20, 30, 40, 50, 60, 70, 80),
            auto_consolidate=False,
            retrieval_only=True,
        )
        self.assertGreater(high["target_strength"], low["target_strength"])
        self.assertGreaterEqual(high["target_margin"], low["target_margin"] - 0.05)

    def test_rehearsal_summary_has_dose_keys(self):
        rows = run_rehearsal(
            seeds=1,
            cue_days=(30,),
            doses=(0, 3),
            template_names=("workplace",),
            condition_names=("full", "baseline_rag"),
            profile_names=("neurotic",),
        )
        summary = summarize_rehearsal(rows)
        self.assertIn("workplace|30|0|full|flashback", summary["cells"])
        self.assertIn("dose_deltas", summary)
        self.assertIn("target_margin", summary["dose_deltas"])
        self.assertEqual(summary["meta"]["n_runs"], 8)


if __name__ == "__main__":
    unittest.main()

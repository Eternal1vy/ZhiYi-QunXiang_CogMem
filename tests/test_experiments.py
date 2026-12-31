from __future__ import annotations

import unittest

from cogmem.experiments.flashback import run_flashback
from cogmem.experiments.mechanisms import run_probes
from cogmem.personas import make_profile


class ExperimentTests(unittest.TestCase):
    def test_flashback_run_has_required_metrics(self):
        row = run_flashback("full", make_profile("neurotic"), seed=0, cue_kind="flashback")
        for key in (
            "target_rank",
            "target_margin",
            "target_strength",
            "pulse_share",
            "delta_v",
            "delta_a",
            "trajectory",
        ):
            self.assertIn(key, row)
        self.assertEqual(len(row["trajectory"]), 11)

    def test_control_run_is_paired(self):
        flash = run_flashback("full", make_profile("neurotic"), seed=1, cue_kind="flashback")
        control = run_flashback("full", make_profile("neurotic"), seed=1, cue_kind="control")
        self.assertEqual(flash["seed"], control["seed"])
        self.assertEqual(flash["target_rank"], 1.0)
        self.assertGreaterEqual(control["target_rank"], 1.0)

    def test_probes_return_expected_keys(self):
        probes = run_probes()
        self.assertIn("trace", probes)
        self.assertIn("pulse", probes)
        self.assertIn("confirmation", probes)
        self.assertIn("noise", probes)
        self.assertIn("schema", probes)
        self.assertIn("system2", probes)
        self.assertGreater(probes["trace"]["power_ratio"], probes["trace"]["exp_ratio"])
        self.assertGreater(probes["confirmation"]["on_delta"], 0.0)
        self.assertEqual(probes["system2"]["triggered"], 1.0)


if __name__ == "__main__":
    unittest.main()

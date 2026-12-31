from __future__ import annotations

import unittest

from cogmem.experiments.schema_stress import run_schema_stress, summarize_schema_stress


class SchemaStressTests(unittest.TestCase):
    def test_schema_stress_conditions(self):
        rows = run_schema_stress(seeds=2)
        self.assertEqual(len(rows), 6)
        self.assertEqual({row["condition"] for row in rows}, {"control", "gradual", "abrupt"})
        summary = summarize_schema_stress(rows)
        self.assertIn("abrupt_minus_gradual|max_jump", summary["paired"])
        self.assertIn("final_components", summary["cells"]["abrupt"])

    def test_abrupt_has_larger_single_jump(self):
        rows = run_schema_stress(seeds=2)
        abrupt = [row for row in rows if row["condition"] == "abrupt"]
        gradual = [row for row in rows if row["condition"] == "gradual"]
        self.assertGreater(
            sum(row["max_jump"] for row in abrupt) / len(abrupt),
            sum(row["max_jump"] for row in gradual) / len(gradual),
        )


if __name__ == "__main__":
    unittest.main()

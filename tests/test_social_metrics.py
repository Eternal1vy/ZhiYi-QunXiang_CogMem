from __future__ import annotations

import unittest

from cogmem.social import (
    GroupSpec,
    MediaOutlet,
    SocialConfig,
    SocialKernel,
)
from cogmem.social.metrics import (
    half_life,
    intervention_efficacy,
    js_divergence,
    sdqc_distribution,
    t50,
)


class SocialMetricTests(unittest.TestCase):
    def test_macro_metrics(self):
        series = [
            {"round": 0, "mean_belief": 0.2, "penetration": 0.0},
            {"round": 1, "mean_belief": 0.5, "penetration": 0.3},
            {"round": 2, "mean_belief": 0.8, "penetration": 0.6},
            {"round": 3, "mean_belief": 0.7, "penetration": 0.5},
            {"round": 4, "mean_belief": 0.5, "penetration": 0.4},
        ]
        self.assertEqual(t50(series), 2)
        self.assertEqual(half_life(series, intervention_round=2, baseline_mean=0.2), 2)
        control = [{"round": 0, "mean_belief": 0.2}]
        treatment = [{"round": 0, "mean_belief": 0.5}]
        self.assertAlmostEqual(intervention_efficacy(control, treatment), 0.3)

    def test_sdqc_and_js(self):
        p = {"Support": 0.5, "Deny": 0.5, "Query": 0.0, "Comment": 0.0}
        self.assertEqual(js_divergence(p, p), 0.0)
        self.assertGreater(
            js_divergence(
                p,
                {"Support": 0.0, "Deny": 0.0, "Query": 1.0, "Comment": 0.0},
            ),
            0.0,
        )

    def test_kernel_records_expressions(self):
        kernel = SocialKernel(
            [
                GroupSpec("A", "engineer", count=1, role="engineer"),
                GroupSpec("C", "company", count=1, role="company", trust={"A": 0.5}),
            ],
            SocialConfig(seed=1, condition="none", rounds=5),
            outlets=[
                MediaOutlet("media", "科技媒体", reach=0.8, credibility=0.5),
                MediaOutlet("company", "公司公告", kind="company", reach=0.8, credibility=0.4),
            ],
        )
        try:
            kernel.start_round()
            kernel.publish("media", "工程师称手表上传健康数据。", stance=0.8)
            kernel.publish("company", "公司澄清：仅匿名化数据。", kind="debunk", stance=0.0)
            self.assertEqual(len(kernel.expressions), 2)
            dist = sdqc_distribution(
                [
                    {"sdqc": kernel.expressions[0].sdqc},
                    {"sdqc": kernel.expressions[1].sdqc},
                ]
            )
            self.assertAlmostEqual(dist["Support"], 0.5)
            self.assertAlmostEqual(dist["Deny"], 0.5)
            snapshot = kernel.snapshot()
            self.assertEqual(len(snapshot["expressions"]), 2)
            self.assertEqual(snapshot["expressions"][1]["sdqc"], "Deny")
        finally:
            kernel.close()


if __name__ == "__main__":
    unittest.main()

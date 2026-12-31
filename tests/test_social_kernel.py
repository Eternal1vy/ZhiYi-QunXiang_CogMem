from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from cogmem.social import Message, SocialConfig, SocialKernel
from cogmem.social.pack import load_pack

PACK = load_pack("smartwatch_privacy")


def make_kernel(**overrides) -> SocialKernel:
    params = dict(
        seed=0,
        condition="none",
        rounds=10,
        claim_id=PACK.script["claim_id"],
    )
    params.update(overrides)
    return SocialKernel(
        list(PACK.groups),
        SocialConfig(**params),
        outlets=list(PACK.outlets),
        seed=params["seed"],
        behavior=PACK.behavior,
        copy=PACK.copy,
    )


class SocialKernelTests(unittest.TestCase):
    def test_population_groups_and_influence(self):
        kernel = make_kernel()
        try:
            self.assertEqual(len(kernel.agents), 25)
            groups = {g.group_id: g for g in kernel.group_snapshots()}
            self.assertEqual(
                {gid: g.count for gid, g in groups.items()},
                {"A": 3, "B": 3, "C": 2, "D": 14, "E": 3},
            )
            self.assertEqual(groups["A"].role, "engineer")
            self.assertEqual(groups["D"].behavior_counts, {"feature_on": 14})
            self.assertGreater(groups["B"].influence, groups["D"].influence)
            self.assertGreater(groups["D"].count, groups["B"].count)
            self.assertGreater(groups["D"].belief_variance, 0.0)
            self.assertGreater(groups["D"].valence_variance, 0.0)
        finally:
            kernel.close()

    def test_media_record_timestamp_influence_and_group_emotion(self):
        kernel = make_kernel()
        try:
            kernel.start_round()
            record = kernel.publish(
                "tech_daily",
                "工程师称手表上传健康数据，可能监听用户。",
                stance=0.8,
            )
            self.assertEqual(record.round, 1)
            self.assertEqual(record.outlet_id, "tech_daily")
            self.assertAlmostEqual(record.influence, 0.85 * 0.55, places=6)
            self.assertIsNotNone(record.timestamp)
            self.assertEqual(len(kernel.public_records), 1)
            self.assertEqual(len(kernel.trace), 21)
            snapshot = kernel.snapshot()
            self.assertEqual(len(snapshot["groups"]), 5)
            self.assertIn("valence_variance", snapshot["groups"][0])
            self.assertEqual(len(snapshot["public_records"]), 1)
            self.assertIn("timestamp", snapshot["public_records"][0])
            self.assertGreater(len(snapshot["network"]["edges"]), 0)
            self.assertIn("media_agenda", snapshot)
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "society.json"
                kernel.export_snapshot(path)
                data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["round"], 1)
        finally:
            kernel.close()

    def test_behavior_policy_is_sticky_for_heavy_user(self):
        kernel = make_kernel()
        try:
            d = next(a for a in kernel.agents.values() if a.role == "heavy_user")
            d.claim().belief = 0.9
            d.trust_in_company = 0.05
            d.kernel.state = d.kernel.state.model_copy(update={"arousal": 0.95})
            kernel.apply_behavior_policy()
            self.assertEqual(d.behavior, "disabled")
            d.claim().belief = 0.0
            kernel.apply_behavior_policy()
            self.assertEqual(d.behavior, "disabled")
        finally:
            kernel.close()

    def test_auto_forward_uses_network(self):
        kernel = make_kernel(auto_forward=True)
        try:
            next(a for a in kernel.agents.values() if a.group_id == "A").claim().belief = 0.95
            kernel.run_round()
            self.assertGreater(len(kernel.pending), 0)
            self.assertGreater(len(kernel.network.edges), 0)
        finally:
            kernel.close()

    def test_public_expression_policy(self):
        kernel = make_kernel(seed=2, base_public_rate=1.0)
        try:
            kernel.start_round()
            kernel.public_pending = kernel.apply_public_expressions()
            self.assertGreater(len(kernel.public_pending), 0)
            self.assertEqual(len(kernel.expressions), 0)
            next_snapshot = kernel.run_round()
            self.assertGreater(len(next_snapshot["expressions"]), 0)
            self.assertTrue(
                any(
                    e["visibility"] in ("public", "media", "post")
                    for e in next_snapshot["expressions"]
                )
            )
        finally:
            kernel.close()

    def test_media_agenda_updates(self):
        kernel = make_kernel()
        try:
            kernel.start_round()
            kernel.publish("tech_daily", "传闻一", stance=0.9, deliver=False)
            kernel.publish("tech_daily", "传闻二", stance=0.9, deliver=False)
            self.assertGreater(kernel.media_agenda["tech_daily"][kernel.claim_id], 0.0)
        finally:
            kernel.close()

    def test_run_round_with_media(self):
        kernel = make_kernel()
        try:
            snapshot = kernel.run_round(
                media=[
                    {
                        "outlet_id": "company_blog",
                        "content": "公司公告：仅匿名化数据用于算法优化。",
                        "stance": 0.0,
                    }
                ]
            )
            self.assertEqual(snapshot["round"], 1)
            self.assertEqual(len(kernel.public_records), 1)
            self.assertEqual(kernel.public_records[0].outlet_id, "company_blog")
        finally:
            kernel.close()

    def test_micro_macro_coupling_changes_belief_update(self):
        kernels = []
        gains = []
        try:
            for coupling in (0.0, 1.0):
                kernel = make_kernel(micro_macro_coupling=coupling)
                kernels.append(kernel)
                receiver = next(
                    a for a in kernel.agents.values() if a.role == "heavy_user"
                )
                receiver.kernel.state = receiver.kernel.state.model_copy(
                    update={"arousal": 1.0, "uncertainty": 1.0}
                )
                message = Message(
                    id=f"coupling-{coupling}",
                    round=1,
                    sender="A-1",
                    recipients=(receiver.name,),
                    text="测试消息",
                    claim_id=kernel.claim_id,
                    stance=0.8,
                    credibility=0.9,
                    kind="comment",
                    visibility="private",
                    sdqc="Support",
                )
                before, after, _ = receiver.receive(message, kernel.config, 1)
                gains.append(after - before)
            self.assertGreater(gains[1], gains[0])
        finally:
            for kernel in kernels:
                kernel.close()

    def test_group_norm_updates_kernel_uncertainty(self):
        kernels = []
        uncertainties = []
        try:
            for coupling in (0.0, 1.0):
                kernel = make_kernel(micro_macro_coupling=coupling)
                kernels.append(kernel)
                d = next(a for a in kernel.agents.values() if a.role == "heavy_user")
                d.claim().belief = 0.95
                d.kernel.state = d.kernel.state.model_copy(update={"uncertainty": 0.2})
                kernel.apply_group_norms()
                uncertainties.append(d.kernel.state.uncertainty)
            self.assertGreater(uncertainties[1], uncertainties[0])
        finally:
            for kernel in kernels:
                kernel.close()


if __name__ == "__main__":
    unittest.main()

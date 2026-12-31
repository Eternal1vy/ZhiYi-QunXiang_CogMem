from __future__ import annotations

import unittest

from cogmem.social import SocialConfig
from cogmem.social.world import MultiAgentWorld, close_agents, make_agents


def run(condition: str, seed: int = 0):
    agents = make_agents(seed)
    world = MultiAgentWorld(agents, SocialConfig(seed=seed, condition=condition, rounds=10))
    traces, summary = world.run()
    close_agents(agents)
    return traces, summary


class SocialMVPTests(unittest.TestCase):
    def test_claim_state_visibility_and_expression_fields(self):
        traces, _ = run("debunk")
        agents = {row.agent for row in traces}
        self.assertTrue({"A", "B", "C", "D"} <= agents)
        self.assertTrue(any(row.visibility == "public" for row in traces))
        self.assertTrue(any(row.visibility == "private" for row in traces))
        self.assertTrue(all(0.0 <= row.confidence <= 1.0 for row in traces))
        self.assertTrue(all(row.claim_id == "rumor_1" for row in traces))
        none_traces, _ = run("none")
        self.assertTrue(any(row.forwarded for row in none_traces))

    def test_trace_and_world_json_export(self):
        import json
        import tempfile
        from pathlib import Path

        agents = make_agents(1)
        world = MultiAgentWorld(agents, SocialConfig(seed=1, condition="none", rounds=3))
        world.run()
        with tempfile.TemporaryDirectory() as tmp:
            trace_path = Path(tmp) / "trace.jsonl"
            world_path = Path(tmp) / "world.json"
            world.export_trace_jsonl(trace_path)
            world.export_world_json(world_path)
            rows = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines()]
            data = json.loads(world_path.read_text(encoding="utf-8"))
        close_agents(agents)
        self.assertGreater(len(rows), 0)
        self.assertIn("text", rows[0])
        self.assertEqual(len(data["agents"]), 5)
        self.assertGreater(len(data["edges"]), 0)

    def test_trace_and_summary_are_populated(self):
        traces, summary = run("none")
        self.assertGreater(len(traces), 0)
        self.assertEqual(len(summary), 10)
        self.assertTrue(all(0.0 <= row.belief_after <= 1.0 for row in traces))
        self.assertGreater(summary[-1].total_shares, 0)

    def test_debunk_reduces_final_mean(self):
        _, none = run("none")
        _, debunk = run("debunk")
        self.assertLess(debunk[-1].mean_belief, none[-1].mean_belief)
        self.assertLessEqual(debunk[-1].total_shares, none[-1].total_shares)

    def test_prebunk_reduces_final_mean(self):
        _, none = run("none")
        _, prebunk = run("prebunk")
        self.assertLess(prebunk[-1].mean_belief, none[-1].mean_belief)

    def test_same_seed_is_reproducible(self):
        a, sa = run("none", seed=3)
        b, sb = run("none", seed=3)
        self.assertEqual([r.belief_after for r in a], [r.belief_after for r in b])
        self.assertEqual([r.mean_belief for r in sa], [r.mean_belief for r in sb])


if __name__ == "__main__":
    unittest.main()

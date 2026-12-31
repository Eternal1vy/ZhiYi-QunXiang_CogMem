from __future__ import annotations

import unittest

from cogmem.config import SchemaConfig
from cogmem.personas import make_profile
from cogmem.schema import BeliefGraph, BeliefUpdater


class SchemaTests(unittest.TestCase):
    def test_high_confidence_updates_less(self):
        profile = make_profile("balanced")
        cfg = SchemaConfig()
        updater = BeliefUpdater(cfg)
        axis = "people_trustworthy"
        deltas = {}
        for label, confidence in (("high", 0.85), ("low", 0.2)):
            beliefs = {k: v.model_copy(deep=True) for k, v in profile.personality.beliefs.items()}
            beliefs[axis] = beliefs[axis].model_copy(update={"value": 0.0, "confidence": confidence})
            personality = profile.personality.model_copy(update={"beliefs": beliefs})
            _, outcome = updater.update(personality, {axis: -0.9}, uncertainty=0.6, graph=None)
            deltas[label] = abs(outcome.updates[0].after - outcome.updates[0].before)
        self.assertGreater(deltas["low"], deltas["high"])

    def test_repeated_conflict_can_accommodate(self):
        profile = make_profile("balanced")
        cfg = SchemaConfig(conflict_patience=2)
        updater = BeliefUpdater(cfg)
        axis = "people_trustworthy"
        beliefs = {k: v.model_copy(deep=True) for k, v in profile.personality.beliefs.items()}
        beliefs[axis] = beliefs[axis].model_copy(update={"value": 0.5, "confidence": 0.9})
        personality = profile.personality.model_copy(update={"beliefs": beliefs})
        modes = []
        for _ in range(4):
            personality, outcome = updater.update(
                personality, {axis: -0.9}, uncertainty=0.4, graph=None
            )
            modes.append(outcome.updates[0].mode)
        self.assertIn("accommodate", modes)

    def test_graph_topology_updates_and_prunes(self):
        graph = BeliefGraph()
        before = graph.topology()
        cfg = SchemaConfig(graph_edge_decay=0.2, graph_prune=0.15)
        graph.update(["people_trustworthy"], strength=1.0, cfg=cfg)
        after = graph.topology()
        self.assertLessEqual(after["edge_count"], before["edge_count"])
        self.assertGreaterEqual(after["components"], before["components"])

    def test_graph_edges_stay_bounded(self):
        graph = BeliefGraph()
        cfg = SchemaConfig()
        graph.update(["world_benevolent", "people_trustworthy"], strength=1.0, cfg=cfg)
        for _, _, weight in graph.edge_list():
            self.assertGreaterEqual(weight, 0.0)
            self.assertLessEqual(weight, 1.0)


if __name__ == "__main__":
    unittest.main()

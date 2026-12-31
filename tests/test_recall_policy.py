from __future__ import annotations

import unittest

from cogmem.retrieval import RecallPolicy, apply_recall_policy
from cogmem.types import Affect, MemoryItem, RetrievalResult, ScoredMemory


def scored(mid: str, *, relevance: float, context: float, confirmation: float, score: float) -> ScoredMemory:
    return ScoredMemory(
        memory=MemoryItem(
            id=mid,
            agent_id="p",
            content=mid,
            affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3),
            embedding=[1.0, 0.0],
        ),
        score=score,
        components={
            "relevance": relevance,
            "context": context,
            "confirmation": confirmation,
            "trace": 0.5,
            "unfinished": 0.0,
        },
    )


class RecallPolicyTests(unittest.TestCase):
    def test_gate_can_return_empty(self):
        result = RetrievalResult(
            query="买砂糖橘",
            candidates=[
                scored("target", relevance=0.02, context=0.1, confirmation=0.9, score=2.0),
                scored("other", relevance=0.03, context=0.1, confirmation=0.8, score=1.9),
            ],
        )
        policy = RecallPolicy(gate_threshold=0.5)
        out, meta = apply_recall_policy(result, policy)
        self.assertEqual(out.selected, [])
        self.assertEqual(meta["empty_reason"], "gate")

    def test_margin_top_p_and_cap(self):
        result = RetrievalResult(
            query="例会",
            candidates=[
                scored("a", relevance=0.9, context=0.9, confirmation=0.1, score=3.0),
                scored("b", relevance=0.9, context=0.8, confirmation=0.1, score=2.9),
                scored("c", relevance=0.9, context=0.7, confirmation=0.1, score=2.8),
                scored("d", relevance=0.9, context=0.6, confirmation=0.1, score=2.7),
            ],
        )
        policy = RecallPolicy(
            gate_threshold=0.5,
            margin=0.3,
            top_p=0.5,
            k_max=2,
        )
        out, meta = apply_recall_policy(result, policy)
        self.assertLessEqual(len(out.selected), 2)
        self.assertGreaterEqual(meta["k"], 1)
        self.assertTrue(all(s.memory.id in {"a", "b", "c", "d"} for s in out.selected))

    def test_gate_ignores_confirmation(self):
        # High confirmation must not lift a semantically unrelated memory.
        result = RetrievalResult(
            query="买砂糖橘",
            candidates=[
                scored("target", relevance=0.01, context=0.0, confirmation=1.0, score=99.0),
            ],
        )
        out, _ = apply_recall_policy(result, RecallPolicy(gate_threshold=0.2))
        self.assertEqual(out.selected, [])


if __name__ == "__main__":
    unittest.main()

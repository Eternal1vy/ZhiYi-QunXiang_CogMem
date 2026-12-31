from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

import numpy as np

from cogmem.config import RetrievalConfig, TraceConfig
from cogmem.embeddings import HashingEmbedder
from cogmem.retrieval import retrieve, score_memory
from cogmem.types import Affect, Belief, MemoryItem


def mem(memory_id: str, *, age: float, importance: float, stance: dict[str, float] | None = None,
        unfinished: bool = False, embedding: list[float] | None = None) -> MemoryItem:
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    created = now - timedelta(days=age)
    return MemoryItem(
        id=memory_id,
        agent_id="test",
        content=memory_id,
        created_at=created,
        last_accessed_at=created,
        importance=importance,
        gamma=0.3,
        stance=stance or {},
        unfinished=unfinished,
        embedding=embedding or [1.0, 0.0],
    )


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.cfg = TraceConfig()
        self.retrieval = RetrievalConfig(
            w_relevance=1.0,
            lambda_trace=0.5,
            lambda_context=0.0,
            lambda_confirmation=0.6,
            lambda_unfinished=0.2,
            mmr_lambda=1.0,
        )
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.affect = Affect(valence=0.0, arousal=0.3, uncertainty=0.3)

    def test_confirmation_alignment_changes_score(self):
        beliefs = {"people_trustworthy": Belief(axis="people_trustworthy", value=0.8)}
        consistent = mem("consistent", age=5, importance=0.5, stance={"people_trustworthy": 0.9})
        inconsistent = mem("inconsistent", age=5, importance=0.5, stance={"people_trustworthy": -0.9})
        on = [
            score_memory(m, query_embedding=np.array([1.0, 0.0]), affect=self.affect,
                         beliefs=beliefs, now=self.now, trace_cfg=self.cfg,
                         retrieval_cfg=self.retrieval, scene="")
            for m in (consistent, inconsistent)
        ]
        off_cfg = self.retrieval.model_copy(update={"lambda_confirmation": 0.0})
        off = [
            score_memory(m, query_embedding=np.array([1.0, 0.0]), affect=self.affect,
                         beliefs=beliefs, now=self.now, trace_cfg=self.cfg,
                         retrieval_cfg=off_cfg, scene="")
            for m in (consistent, inconsistent)
        ]
        self.assertGreater(on[0].score, on[1].score)
        self.assertAlmostEqual(off[0].score, off[1].score, places=9)

    def test_unfinished_bonus(self):
        done = mem("done", age=2, importance=0.5, unfinished=False)
        open_item = mem("open", age=2, importance=0.5, unfinished=True)
        scores = [
            score_memory(m, query_embedding=np.array([1.0, 0.0]), affect=self.affect,
                         beliefs={}, now=self.now, trace_cfg=self.cfg,
                         retrieval_cfg=self.retrieval, scene="")
            for m in (done, open_item)
        ]
        self.assertGreater(scores[1].score, scores[0].score)

    def test_trace_term_prefers_old_salient_memory(self):
        old = mem("old", age=30, importance=0.9)
        recent = mem("recent", age=1, importance=0.35)
        cfg = self.retrieval.model_copy(
            update={"w_relevance": 0.0, "lambda_trace": 1.0, "lambda_context": 0.0,
                    "lambda_confirmation": 0.0, "lambda_unfinished": 0.0}
        )
        scores = [
            score_memory(m, query_embedding=np.array([1.0, 0.0]), affect=self.affect,
                         beliefs={}, now=self.now, trace_cfg=self.cfg,
                         retrieval_cfg=cfg, scene="")
            for m in (old, recent)
        ]
        self.assertGreater(scores[0].score, scores[1].score)

    def test_retrieve_returns_top_k_and_components(self):
        memories = [mem(f"m{i}", age=i, importance=0.5) for i in range(5)]
        cfg = self.retrieval.model_copy(update={"top_k": 2, "mmr_lambda": 1.0})
        result = retrieve(memories, query="q", query_embedding=np.array([1.0, 0.0]),
                          affect=self.affect, beliefs={}, now=self.now,
                          trace_cfg=self.cfg, retrieval_cfg=cfg)
        self.assertEqual(len(result.selected), 2)
        self.assertIn("trace", result.selected[0].components)
        self.assertIn("confirmation", result.selected[0].components)

    def test_cosine_embedder_similarity(self):
        embedder = HashingEmbedder(64)
        a = embedder.embed("周一例会 方案")
        b = embedder.embed("周一例会 方案")
        c = embedder.embed("咖啡 阳光")
        self.assertGreater(float(np.dot(a, b)), float(np.dot(a, c)))


if __name__ == "__main__":
    unittest.main()

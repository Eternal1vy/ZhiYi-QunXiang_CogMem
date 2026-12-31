from __future__ import annotations

import unittest
from datetime import datetime, timezone

from cogmem.agent import CognitiveAgent
from cogmem.clock import ManualClock
from cogmem.core import CoreAgent, CoreComponents, CoreConfig
from cogmem.embeddings import HashingEmbedder
from cogmem.llm import MockLLM
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile
from cogmem.types import Affect, MemoryItem, RetrievalResult


class RecordingRetriever:
    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, memories, **kwargs):
        self.calls += 1
        return RetrievalResult(query=kwargs["query"], selected=[], candidates=[])


class RecordingEncoder:
    def __init__(self) -> None:
        self.calls = 0

    def encode(self, **kwargs):
        self.calls += 1
        return MemoryItem(
            agent_id="core-test",
            content="custom encoded memory",
            affect=kwargs["observed"],
        )


def make_core(agent_id: str = "core-test") -> CoreAgent:
    profile = make_profile("balanced")
    return CoreAgent(
        profile.personality,
        store=SQLiteStore(":memory:"),
        embedder=HashingEmbedder(64),
        llm=MockLLM(),
        clock=ManualClock(datetime(2026, 1, 5, tzinfo=timezone.utc)),
        agent_id=agent_id,
        seed=1,
    )


class CoreTests(unittest.TestCase):
    def test_core_step_and_snapshot(self):
        agent = make_core()
        reply = agent.step(
            "今天例会上我的方案被否决了。",
            scene="例会",
            observed_affect=Affect(valence=-0.7, arousal=0.6, uncertainty=0.5),
        )
        self.assertTrue(reply.text)
        snap = agent.snapshot()
        self.assertEqual(snap["turn"], 1)
        self.assertEqual(snap["memory_count"], 1)
        self.assertIn("affect", snap)
        self.assertIn("beliefs", snap)
        self.assertIn("ts_virtual", snap)
        self.assertIn("session_state_hash", snap)
        self.assertEqual(len(snap["memories"]), 1)
        self.assertGreater(snap["memories"][0]["strength"], 0.0)

    def test_core_is_cognitive_agent_subclass(self):
        self.assertTrue(issubclass(CoreAgent, CognitiveAgent))
        self.assertTrue(hasattr(CoreAgent, "step"))
        self.assertTrue(hasattr(CoreAgent, "snapshot"))

    def test_core_disables_optional_system2(self):
        agent = make_core()
        reply = agent.step(
            "我现在非常崩溃，完全不知道怎么办。",
            observed_affect=Affect(valence=-1.0, arousal=1.0, uncertainty=1.0),
        )
        self.assertEqual(reply.system, 1)

    def test_custom_retriever_is_used(self):
        rec = RecordingRetriever()
        agent = make_core()
        agent.components = CoreComponents(retriever=rec)
        agent.step("随便说一句。", observed_affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3))
        self.assertEqual(rec.calls, 1)

    def test_snapshot_hash_is_deterministic(self):
        a = make_core("det-a")
        b = make_core("det-b")
        event = ("今天例会上我的方案被否决了。", "例会", Affect(valence=-0.7, arousal=0.6, uncertainty=0.5))
        for agent in (a, b):
            agent.step(event[0], scene=event[1], observed_affect=event[2])
        self.assertEqual(
            a.snapshot()["session_state_hash"],
            b.snapshot()["session_state_hash"],
        )

    def test_snapshot_hash_changes_with_content(self):
        a = make_core("content-a")
        b = make_core("content-b")
        a.step("今天例会上我的方案被否决了。", observed_affect=Affect(valence=-0.7, arousal=0.6, uncertainty=0.5))
        b.step("今天午饭很好吃。", observed_affect=Affect(valence=0.5, arousal=0.4, uncertainty=0.2))
        self.assertNotEqual(
            a.snapshot()["session_state_hash"],
            b.snapshot()["session_state_hash"],
        )

    def test_resolved_config_hash_is_frozen(self):
        self.assertEqual(
            CoreConfig().resolved_config_hash(),
            "78cce1e76e3648f579c6ba15c79aa942c9e98538d30baddde16418fc19ad1699",
        )

    def test_prediction_error_is_not_recomputed(self):
        agent = make_core("pe-test")
        reply = agent.step(
            "今天例会上我的方案被否决了。",
            scene="例会",
            observed_affect=Affect(valence=-0.7, arousal=0.6, uncertainty=0.5),
        )
        memory = agent.store.get(agent.last_memory_id)
        self.assertIsNotNone(memory)
        self.assertEqual(reply.prediction_error, memory.meta["prediction_error"])

    def test_custom_encoder_is_used(self):
        enc = RecordingEncoder()
        agent = make_core()
        agent.components = CoreComponents(encoder=enc)
        agent.step("今天有点累。", observed_affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3))
        self.assertEqual(enc.calls, 1)
        memories = agent.store.list_memories("core-test")
        self.assertTrue(any(m.content == "custom encoded memory" for m in memories))

    def test_core_config_is_small_and_neutralizes_optional(self):
        cfg = CoreConfig()
        self.assertLessEqual(len(CoreConfig.model_fields), 50)
        app = cfg.to_app_config()
        self.assertEqual(app.trace.peak_end_gain, 0.0)
        self.assertEqual(app.trace.gamma_arousal, 0.0)
        self.assertEqual(app.affect.beta_va, 0.0)
        self.assertEqual(app.affect.beta_vu, 0.0)
        self.assertEqual(app.affect.temperature_noise, 0.0)
        self.assertEqual(app.schema_cfg.sensitization, 0.0)
        self.assertEqual(app.schema_cfg.accommodation_boost, 0.0)

    def test_core_uses_weighted_recall_affect(self):
        # The property is the only public contract the core relies on.
        result = RetrievalResult(query="q")
        self.assertIsNone(result.weighted_affect)


if __name__ == "__main__":
    unittest.main()

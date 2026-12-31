from __future__ import annotations

import unittest

from cogmem.agent import CognitiveAgent
from cogmem.clock import ManualClock
from cogmem.config import load_config
from cogmem.llm import MockLLM
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile
from cogmem.types import Affect


class AgentTests(unittest.TestCase):
    def make_agent(self, *, enable_affect: bool = True):
        cfg = load_config()
        profile = make_profile("balanced")
        store = SQLiteStore(":memory:")
        agent = CognitiveAgent(
            profile.personality,
            store=store,
            config=cfg,
            llm=MockLLM(),
            clock=ManualClock(),
            affect_cfg=profile.affect,
            retrieval_cfg=profile.retrieval,
            seed=1,
            enable_affect=enable_affect,
            enable_schema=enable_affect,
        )
        return agent, store

    def test_chat_stores_episode_and_returns_affect(self):
        agent, store = self.make_agent()
        reply = agent.chat(
            "今天例会上，我的方案被否决了，我有点难受。",
            scene="例会",
            observed_affect=Affect(valence=-0.7, arousal=0.6, uncertainty=0.5),
        )
        self.assertTrue(reply.text)
        self.assertEqual(store.count(), 1)
        self.assertLess(reply.affect.valence, 0.0)
        self.assertIn("retrieval", reply.meta)
        self.assertIn("schema", reply.meta)

    def test_assistant_reply_is_stored_with_memory(self):
        agent, store = self.make_agent()
        reply = agent.chat(
            "今天把方案讲完了，感觉还行。",
            observed_affect=Affect(valence=0.2, arousal=0.4, uncertainty=0.3),
        )
        memory = store.get(reply.meta["memory_id"])
        self.assertIsNotNone(memory)
        self.assertEqual(memory.assistant_reply, reply.text)

    def test_second_turn_can_retrieve_first(self):
        agent, _ = self.make_agent()
        first = agent.chat(
            "上周例会上，主管当众否决了我的方案，我觉得被背叛了。",
            scene="例会",
            observed_affect=Affect(valence=-0.8, arousal=0.7, uncertainty=0.6),
        )
        second = agent.chat(
            "又到周一例会了，主管问谁先讲方案。",
            scene="例会",
            observed_affect=Affect(valence=-0.1, arousal=0.4, uncertainty=0.5),
        )
        self.assertIn(first.meta["memory_id"], second.retrieved_ids)

    def test_baseline_has_neutral_affect(self):
        agent, _ = self.make_agent(enable_affect=False)
        reply = agent.chat(
            "我被当众否决了，很难受。",
            observed_affect=Affect(valence=-0.9, arousal=0.8, uncertainty=0.7),
        )
        self.assertEqual(reply.affect.valence, 0.0)
        self.assertEqual(reply.affect.arousal, 0.0)
        self.assertEqual(reply.system, 1)

    def test_same_seed_reproduces_reply(self):
        a1, _ = self.make_agent()
        a2, _ = self.make_agent()
        text = "今天有点累，但还是把代码跑通了。"
        r1 = a1.chat(text, observed_affect=Affect(valence=0.1, arousal=0.3, uncertainty=0.2))
        r2 = a2.chat(text, observed_affect=Affect(valence=0.1, arousal=0.3, uncertainty=0.2))
        self.assertEqual(r1.text, r2.text)
        self.assertAlmostEqual(r1.affect.valence, r2.affect.valence, places=9)
        self.assertAlmostEqual(r1.temperature, r2.temperature, places=9)


if __name__ == "__main__":
    unittest.main()

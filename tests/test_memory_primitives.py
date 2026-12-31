from __future__ import annotations

import unittest
from datetime import datetime, timezone

from cogmem.clock import ManualClock
from cogmem.core import CoreConfig
from cogmem.embeddings import HashingEmbedder
from cogmem.kernel import Kernel
from cogmem.llm import MockLLM
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile
from cogmem.types import MemoryItem


class MemoryPrimitiveTests(unittest.TestCase):
    def test_memory_item_roundtrip(self):
        store = SQLiteStore(":memory:")
        try:
            item = MemoryItem(
                agent_id="a",
                content="昨天提交了申请。",
                session_id="s1",
                episode_id="ep-1",
                recorded_at=datetime(2026, 3, 10, tzinfo=timezone.utc),
                source_role="user",
                source_message_id="msg-1",
            )
            store.upsert(item)
            got = store.get(item.id)
            self.assertEqual(got.session_id, "s1")
            self.assertEqual(got.episode_id, "ep-1")
            self.assertEqual(got.source_role, "user")
            self.assertEqual(got.source_message_id, "msg-1")
            self.assertEqual(got.recorded_at, datetime(2026, 3, 10, tzinfo=timezone.utc))
        finally:
            store.close()

    def test_kernel_stores_session_and_recorded_at(self):
        p = make_profile("balanced")
        k = Kernel(
            p.personality,
            core_config=CoreConfig(),
            store=SQLiteStore(":memory:"),
            embedder=HashingEmbedder(64),
            llm=MockLLM(),
            clock=ManualClock(datetime(2026, 3, 10, tzinfo=timezone.utc)),
        )
        try:
            k.start_episode("ep-1", session_id="s1")
            k.step("昨天提交了申请。")
            memory = k.store.get(k.last_memory_id)
            self.assertEqual(memory.session_id, "s1")
            self.assertEqual(memory.episode_id, "ep-1")
            self.assertEqual(memory.recorded_at, datetime(2026, 3, 10, tzinfo=timezone.utc))
            self.assertEqual(memory.source_role, "user")
            self.assertEqual(k.snapshot()["memories"][0]["session_id"], "s1")
        finally:
            k.store.close()


if __name__ == "__main__":
    unittest.main()

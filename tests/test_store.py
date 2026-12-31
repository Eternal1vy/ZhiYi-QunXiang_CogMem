from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from cogmem.memory.store import SQLiteStore
from cogmem.types import Affect, MemoryItem, TracePulse


class StoreTests(unittest.TestCase):
    def test_roundtrip_preserves_pulses_and_embedding(self):
        now = datetime.now(timezone.utc)
        memory = MemoryItem(
            agent_id="a",
            content="周一例会 方案",
            created_at=now - timedelta(days=2),
            last_accessed_at=now,
            importance=0.8,
            gamma=0.3,
            affect=Affect(valence=-0.8, arousal=0.7, uncertainty=0.6),
            stance={"people_trustworthy": -0.9},
            unfinished=True,
            pulses=[TracePulse(at=now, gain=0.4, tau_days=2.5)],
            embedding=[0.1, 0.2, 0.3],
        )
        with SQLiteStore(":memory:") as store:
            store.upsert(memory)
            loaded = store.get(memory.id)
            self.assertIsNotNone(loaded)
            assert loaded is not None
            self.assertEqual(loaded.importance, 0.8)
            self.assertTrue(loaded.unfinished)
            self.assertEqual(len(loaded.pulses), 1)
            assert loaded.embedding is not None
            for got, want in zip(loaded.embedding, [0.1, 0.2, 0.3]):
                self.assertAlmostEqual(got, want, places=6)
            self.assertEqual(loaded.stance["people_trustworthy"], -0.9)
            self.assertEqual(store.count("a"), 1)
            store.delete_agent("a")
            self.assertEqual(store.count("a"), 0)

    def test_invalidate_preserves_history(self):
        now = datetime.now(timezone.utc)
        memory = MemoryItem(
            agent_id="a",
            content="我住在北京",
            created_at=now,
            last_accessed_at=now,
            importance=0.6,
            gamma=0.3,
            embedding=[1.0, 0.0],
        )
        with SQLiteStore(":memory:") as store:
            store.upsert(memory)
            store.invalidate(memory.id, at=now, supersedes="new")
            loaded = store.get(memory.id)
            assert loaded is not None
            self.assertEqual(loaded.status, "invalid")
            self.assertEqual(loaded.supersedes, "new")
            self.assertIsNotNone(loaded.valid_to)


if __name__ == "__main__":
    unittest.main()

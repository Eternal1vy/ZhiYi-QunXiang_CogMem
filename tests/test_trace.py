from __future__ import annotations

import unittest

from cogmem.config import TraceConfig
from cogmem.memory.trace import (
    consolidate,
    encode_importance,
    gamma_for,
    maybe_sleep,
    trace_strength,
)
from cogmem.types import Affect, MemoryItem


def make_memory(**overrides):
    base = dict(
        agent_id="test",
        content="test memory",
        importance=0.6,
        gamma=0.35,
        t0_days=1.0,
        affect=Affect(valence=-0.5, arousal=0.6, uncertainty=0.4),
    )
    base.update(overrides)
    return MemoryItem(**base)


class TraceTests(unittest.TestCase):
    def test_power_law_has_heavier_tail_than_exponential(self):
        cfg = TraceConfig()
        memory = make_memory(importance=0.9, gamma=0.25)
        now = memory.created_at
        old = now.replace(year=now.year - 1)
        memory = memory.model_copy(update={"created_at": old, "last_accessed_at": old})
        power = trace_strength(memory, now, cfg)
        exp = trace_strength(memory, now, cfg.model_copy(update={"mode": "exponential"}))
        self.assertGreater(power, exp)

    def test_pulse_increases_then_decays(self):
        cfg = TraceConfig()
        memory = make_memory()
        now = memory.created_at
        base = trace_strength(memory, now, cfg)
        consolidated = consolidate(memory, now, cfg)
        self.assertGreater(trace_strength(consolidated, now, cfg), base)
        later = now.replace(year=now.year + 1)
        self.assertLess(
            trace_strength(consolidated, later, cfg),
            trace_strength(consolidated, now, cfg),
        )

    def test_consolidate_does_not_rewrite_importance(self):
        cfg = TraceConfig()
        memory = make_memory(importance=0.6)
        now = memory.created_at
        consolidated = consolidate(memory, now, cfg)
        self.assertEqual(consolidated.importance, memory.importance)
        self.assertGreater(len(consolidated.pulses), len(memory.pulses))

    def test_importance_increases_with_pe_and_arousal(self):
        cfg = TraceConfig()
        low = encode_importance(0.1, 0.1, 0.0, cfg)
        high = encode_importance(0.9, 0.9, -0.8, cfg)
        self.assertGreater(high, low)

    def test_negative_arousal_lowers_gamma(self):
        cfg = TraceConfig()
        calm = gamma_for(0.2, 0.1, cfg)
        intense = gamma_for(-0.9, 0.9, cfg)
        self.assertLess(intense, calm)

    def test_sleep_hysteresis(self):
        cfg = TraceConfig(low_weight=0.5, high_weight=0.8, sleep_patience=1)
        memory = make_memory(importance=0.1)
        now = memory.created_at
        slept = maybe_sleep(memory, now, cfg)
        self.assertEqual(slept.state.value, "dormant")
        revived = maybe_sleep(slept, now, cfg, weight=0.9)
        self.assertEqual(revived.state.value, "active")


if __name__ == "__main__":
    unittest.main()

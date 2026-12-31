from __future__ import annotations

import unittest
from datetime import datetime, timezone

from cogmem.clock import ManualClock
from cogmem.core import CoreConfig
from cogmem.embeddings import HashingEmbedder
from cogmem.kernel import Kernel, PluginRegistry
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile
from plugins.experimental.cross_session_reasoning.context import for_mode
from plugins.experimental.cross_session_reasoning.plugin import register


class CaptureLLM:
    name = "capture"

    def __init__(self):
        self.calls = []
        self.prompts = []

    def complete(self, *, system, user, **kwargs):
        self.calls.append("complete")
        self.prompts.append(user)
        return "ok"

    def complete_json(self, **kwargs):
        self.calls.append("complete_json")
        return "{}"


def _kernel_with_plugin():
    registry = PluginRegistry()
    base = CaptureLLM()
    client = register(registry, base)
    profile = make_profile("balanced")
    kernel = Kernel(
        profile.personality,
        core_config=CoreConfig(),
        store=SQLiteStore(":memory:"),
        embedder=HashingEmbedder(64),
        llm=client,
        clock=ManualClock(datetime(2026, 3, 10, tzinfo=timezone.utc)),
        plugin_registry=registry,
    )
    return kernel, client, base


class CrossSessionPluginTests(unittest.TestCase):
    def test_direct_context_reads_memory_fields(self):
        selected = [
            {
                "id": "a",
                "content": "昨天提交了青禾项目的申请。",
                "session_id": "s1",
                "recorded_at": "2026-03-10",
                "source_role": "user",
            },
            {
                "id": "c",
                "content": "青禾项目昨天获批。",
                "session_id": "s3",
                "recorded_at": "2026-03-15",
                "source_role": "user",
            },
        ]
        ctx = for_mode(
            "F",
            "青禾项目从申请到获批经过几天？",
            selected,
            question_time="2026-03-17",
        )
        self.assertEqual(ctx.trace["interval"]["days"], 5)
        self.assertIn("会话 s1", ctx.text)
        self.assertIn("会话 s3", ctx.text)

    def test_kernel_integration_uses_fields_without_metadata(self):
        kernel, client, base = _kernel_with_plugin()
        try:
            kernel.start_episode("e1", session_id="s1")
            kernel.clock.set(datetime(2026, 3, 10, tzinfo=timezone.utc))
            kernel.step("昨天提交了青禾项目的申请。")
            kernel.end_episode()
            kernel.start_episode("e2", session_id="s2")
            kernel.clock.set(datetime(2026, 3, 15, tzinfo=timezone.utc))
            kernel.step("青禾项目昨天获批。")
            kernel.end_episode()
            before = len(base.calls)
            _, ctx = client.ask(
                kernel,
                "青禾项目从申请到获批经过几天？",
                mode="F",
                question_time="2026-03-17",
            )
            self.assertEqual(ctx.trace["interval"]["days"], 5)
            self.assertIn("相隔 5 个自然日", base.prompts[-1])
            self.assertEqual(len(base.calls) - before, 1)
        finally:
            kernel.store.close()

    def test_mode_b_does_not_inject(self):
        kernel, client, base = _kernel_with_plugin()
        try:
            kernel.start_episode("e1", session_id="s1")
            kernel.step("青禾项目获批。")
            kernel.end_episode()
            before = len(base.calls)
            _, ctx = client.ask(kernel, "青禾项目怎么样？", mode="B")
            self.assertEqual(ctx.text, "")
            self.assertEqual(len(base.calls) - before, 1)
        finally:
            kernel.store.close()

    def test_negative_plan_has_no_interval(self):
        selected = [
            {
                "id": "a",
                "content": "计划明天提交青禾项目的申请。",
                "session_id": "s1",
                "recorded_at": "2026-03-10",
            },
            {
                "id": "b",
                "content": "青禾项目昨天获批。",
                "session_id": "s2",
                "recorded_at": "2026-03-15",
            },
        ]
        ctx = for_mode(
            "F",
            "青禾项目从申请到获批经过几天？",
            selected,
            question_time="2026-03-17",
        )
        self.assertIsNone(ctx.trace["interval"])


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import unittest
from datetime import datetime, timezone

from cogmem.agent import CognitiveAgent
from cogmem.clock import ManualClock
from cogmem.core import CoreConfig
from cogmem.embeddings import HashingEmbedder
from cogmem.kernel import AppraisalPatch, Kernel, StateDelta, TurnContext
from cogmem.llm import MockLLM
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile
from cogmem.types import Affect


class NoopHooks:
    def pre_appraisal(self, ctx: TurnContext):
        return None

    def post_retrieval(self, ctx: TurnContext, result):
        return result

    def post_turn(self, ctx: TurnContext):
        return None


class AppraisalHooks(NoopHooks):
    def pre_appraisal(self, ctx: TurnContext):
        return AppraisalPatch(appraisal=Affect(valence=0.9, arousal=0.1, uncertainty=0.1))


class PostRetrievalHooks(NoopHooks):
    def __init__(self) -> None:
        self.calls = 0

    def post_retrieval(self, ctx: TurnContext, result):
        self.calls += 1
        return result


class PostTurnHooks(NoopHooks):
    def post_turn(self, ctx: TurnContext):
        return StateDelta(
            affect=Affect(valence=0.2, arousal=0.2, uncertainty=0.2),
            beliefs={"people_trustworthy": 0.9},
            plugin_state={"demo": {"count": 1}},
        )


def make_kernel(agent_id: str = "kernel-test", hooks=None) -> Kernel:
    profile = make_profile("balanced")
    return Kernel(
        profile.personality,
        core_config=CoreConfig(),
        store=SQLiteStore(":memory:"),
        embedder=HashingEmbedder(64),
        llm=MockLLM(),
        clock=ManualClock(datetime(2026, 1, 5, tzinfo=timezone.utc)),
        agent_id=agent_id,
        seed=1,
        hooks=hooks,
    )


class KernelTests(unittest.TestCase):
    def test_kernel_is_not_cognitive_agent(self):
        self.assertFalse(issubclass(Kernel, CognitiveAgent))

    def test_kernel_runs_and_snapshots(self):
        kernel = make_kernel()
        reply = kernel.step(
            "今天例会上我的方案被否决了。",
            scene="例会",
            observed_affect=Affect(valence=-0.7, arousal=0.6, uncertainty=0.5),
        )
        self.assertTrue(reply.text)
        self.assertEqual(reply.system, 1)
        snap = kernel.snapshot()
        self.assertEqual(snap["turn"], 1)
        self.assertEqual(snap["memory_count"], 1)
        self.assertIn("session_state_hash", snap)
        self.assertGreater(snap["memories"][0]["strength"], 0.0)

    def test_empty_hooks_do_not_change_hash(self):
        a = make_kernel("empty-a")
        b = make_kernel("empty-b", hooks=[NoopHooks()])
        event = ("今天有点累。", "工位", Affect(valence=0.0, arousal=0.3, uncertainty=0.3))
        for kernel in (a, b):
            kernel.step(event[0], scene=event[1], observed_affect=event[2])
        self.assertEqual(
            a.snapshot()["session_state_hash"],
            b.snapshot()["session_state_hash"],
        )

    def test_pre_appraisal_hook_is_used(self):
        kernel = make_kernel("appraisal", hooks=[AppraisalHooks()])
        kernel.step(
            "今天有点累。",
            observed_affect=Affect(valence=-0.9, arousal=0.9, uncertainty=0.9),
        )
        self.assertGreater(kernel.state.valence, 0.5)

    def test_post_retrieval_hook_is_used(self):
        hooks = PostRetrievalHooks()
        kernel = make_kernel("retrieval", hooks=[hooks])
        kernel.step("今天有点累。", observed_affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3))
        self.assertEqual(hooks.calls, 1)

    def test_post_turn_delta_is_applied_and_hashed(self):
        kernel = make_kernel("delta", hooks=[PostTurnHooks()])
        kernel.step("今天有点累。", observed_affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3))
        snap = kernel.snapshot()
        self.assertEqual(snap["plugin_state"]["demo"]["count"], 1)
        self.assertEqual(snap["beliefs"]["people_trustworthy"], 0.9)
        self.assertAlmostEqual(snap["affect_valence"], 0.2, places=6)

    def test_kernel_can_enable_system2(self):
        kernel = make_kernel("sys2")
        kernel.enable_system2 = True
        reply = kernel.step(
            "你被最信任的人背叛了，我完全崩溃了。",
            observed_affect=Affect(valence=-1.0, arousal=1.0, uncertainty=1.0),
        )
        self.assertEqual(reply.system, 2)
        self.assertGreaterEqual(len(kernel.system2_events), 1)

    def test_kernel_accepts_full_app_config(self):
        cfg = CoreConfig().to_app_config()
        cfg = cfg.model_copy(
            update={
                "trace": cfg.trace.model_copy(update={"peak_end_gain": 0.4}),
                "affect": cfg.affect.model_copy(update={"beta_va": 0.2}),
            }
        )
        profile = make_profile("balanced")
        kernel = Kernel(
            profile.personality,
            app_config=cfg,
            store=SQLiteStore(":memory:"),
            embedder=HashingEmbedder(64),
            llm=MockLLM(),
            clock=ManualClock(datetime(2026, 1, 5, tzinfo=timezone.utc)),
            agent_id="full-config",
            seed=1,
        )
        reply = kernel.step("今天有点累。", observed_affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3))
        self.assertTrue(reply.text)
        self.assertEqual(kernel.config.trace.peak_end_gain, 0.4)
        self.assertEqual(kernel.config.affect.beta_va, 0.2)

    def test_peak_end_encoder_component(self):
        from cogmem.core import CoreComponents
        from cogmem.kernel.examples import PeakEndEncoder

        profile = make_profile("balanced")
        kernel = make_kernel("peak")
        encoder = PeakEndEncoder(
            personality=kernel.personality,
            embedder=kernel.embedder,
            trace_cfg=kernel.trace_cfg,
            agent_id=kernel.agent_id,
        )
        kernel.components = CoreComponents(encoder=encoder)
        kernel.step("例会上我被当众羞辱，最后所有人沉默。", observed_affect=Affect(valence=-0.9, arousal=0.9, uncertainty=0.7))
        memory = kernel.store.get(kernel.last_memory_id)
        self.assertIsNotNone(memory)
        self.assertEqual(memory.agent_id, kernel.agent_id)
        self.assertEqual(memory.meta.get("encoder"), "peak_end")

    def test_rumination_plugin(self):
        from cogmem.kernel.examples import RuminationPlugin

        kernel = make_kernel("rumination", hooks=[RuminationPlugin(threshold=0.2)])
        kernel.step("你被最信任的人背叛了。", observed_affect=Affect(valence=-0.9, arousal=0.8, uncertainty=0.6))
        self.assertGreater(kernel.plugin_state.get("rumination", {}).get("count", 0), 0)
        kernel.step("今天有点累。", observed_affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3))
        self.assertGreater(len(kernel.last_retrieval.selected), 0)

    def test_snapshot_table_persist_and_restore(self):
        a = make_kernel("snap-a")
        a.step("今天例会上我的方案被否决了。", observed_affect=Affect(valence=-0.7, arousal=0.6, uncertainty=0.5))
        sid = a.persist_snapshot("snap-1")
        self.assertEqual(a.store.get_snapshot(sid)["session_state_hash"], a.snapshot()["session_state_hash"])
        b = make_kernel("snap-b")
        b.restore_state(a.store.get_snapshot(sid)["payload"])
        self.assertEqual(a.snapshot()["session_state_hash"], b.snapshot()["session_state_hash"])

    def test_index_assistant_changes_embedding(self):
        plain = make_kernel("plain")
        plain.step("今天有点累。", observed_affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3))
        mem_plain = plain.store.get(plain.last_memory_id)
        self.assertEqual(mem_plain.embedding, plain.embedder.embed(mem_plain.content).tolist())

        indexed = make_kernel("indexed")
        indexed.index_assistant = True
        indexed.step("今天有点累。", observed_affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3))
        mem_indexed = indexed.store.get(indexed.last_memory_id)
        self.assertNotEqual(
            mem_indexed.embedding,
            indexed.embedder.embed(mem_indexed.content).tolist(),
        )

    def test_kernel_export_restore_hash(self):
        a = make_kernel("restore-a")
        a.step("今天例会上我的方案被否决了。", observed_affect=Affect(valence=-0.7, arousal=0.6, uncertainty=0.5))
        state = a.export_state()
        b = make_kernel("restore-b")
        b.restore_state(state)
        self.assertEqual(a.snapshot()["session_state_hash"], b.snapshot()["session_state_hash"])
        self.assertEqual(a.snapshot()["memory_count"], b.snapshot()["memory_count"])

    def test_peak_end_plugin_post_episode_patch(self):
        from cogmem.kernel.examples import PeakEndPlugin

        kernel = make_kernel("peak-episode", hooks=[PeakEndPlugin()])
        kernel.start_episode("ep-1")
        kernel.step("例会上我被当众羞辱。", observed_affect=Affect(valence=-0.9, arousal=0.9, uncertainty=0.7))
        kernel.step("回家后我慢慢平静下来。", observed_affect=Affect(valence=-0.1, arousal=0.3, uncertainty=0.4))
        kernel.end_episode()
        memories = [kernel.store.get(mid) for mid in kernel.episode_memory_ids]
        self.assertTrue(any(m is not None for m in memories))
        patched = [m for m in memories if m is not None and m.importance_adjustment > 0]
        self.assertGreaterEqual(len(patched), 2)
        self.assertTrue(any(a.get("stage") == "post_episode" for a in kernel.plugin_audit))

    def test_hook_binding_name_in_audit(self):
        from cogmem.kernel import HookBinding, MemoryPatch

        class PatchHooks:
            def pre_encode(self, ctx, memory):
                return MemoryPatch(memory_id=memory.id, importance_delta=0.1, reason="bound")

            def pre_appraisal(self, ctx): return None
            def post_retrieval(self, ctx, result): return result
            def pre_belief(self, ctx): return None
            def post_turn(self, ctx): return None
            def post_episode(self, ctx): return None

        kernel = make_kernel(
            "binding",
            hooks=[HookBinding("peak_end", PatchHooks(), priority=5)],
        )
        kernel.step("今天有点累。", observed_affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3))
        self.assertTrue(any(a.get("plugin_name") == "peak_end" for a in kernel.plugin_audit))

    def test_registry_plugin_name_in_audit(self):
        from cogmem.kernel import MemoryPatch, PluginManifest, PluginRegistry

        class PatchHooks:
            def pre_encode(self, ctx, memory):
                return MemoryPatch(memory_id=memory.id, importance_delta=0.1, reason="named")

            def pre_appraisal(self, ctx): return None
            def post_retrieval(self, ctx, result): return result
            def pre_belief(self, ctx): return None
            def post_turn(self, ctx): return None
            def post_episode(self, ctx): return None

        reg = PluginRegistry()
        reg.register(
            PluginManifest(
                name="named_patch",
                hooks=("pre_encode",),
                state_namespace="named_patch",
            ),
            PatchHooks(),
        )
        profile = make_profile("balanced")
        kernel = Kernel(
            profile.personality,
            core_config=CoreConfig(),
            store=SQLiteStore(":memory:"),
            embedder=HashingEmbedder(64),
            llm=MockLLM(),
            clock=ManualClock(datetime(2026, 1, 5, tzinfo=timezone.utc)),
            agent_id="named",
            seed=1,
            plugin_registry=reg,
        )
        kernel.step("今天有点累。", observed_affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3))
        self.assertTrue(any(a.get("plugin_name") == "named_patch" for a in kernel.plugin_audit))

    def test_pre_encode_memory_patch_and_audit(self):
        from cogmem.kernel import MemoryPatch

        class PatchHooks:
            def pre_encode(self, ctx, memory):
                return MemoryPatch(
                    memory_id=memory.id,
                    importance_delta=0.2,
                    reason="test patch",
                )

            def pre_appraisal(self, ctx):
                return None

            def post_retrieval(self, ctx, result):
                return result

            def pre_belief(self, ctx):
                return None

            def post_turn(self, ctx):
                return None

            def post_episode(self, ctx):
                return None

        kernel = make_kernel("patch", hooks=[PatchHooks()])
        kernel.step("今天有点累。", observed_affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3))
        memory = kernel.store.get(kernel.last_memory_id)
        self.assertIsNotNone(memory)
        self.assertAlmostEqual(memory.importance_adjustment, 0.2, places=6)
        self.assertTrue(any(a.get("stage") == "pre_encode" for a in kernel.plugin_audit))

    def test_plugin_exception_is_isolated(self):
        class BadHooks:
            def pre_appraisal(self, ctx):
                raise RuntimeError("boom")

            def post_retrieval(self, ctx, result):
                return result

            def pre_belief(self, ctx):
                return None

            def post_turn(self, ctx):
                return None

            def post_episode(self, ctx):
                return None

        kernel = make_kernel("bad", hooks=[BadHooks()])
        reply = kernel.step("今天有点累。", observed_affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3))
        self.assertTrue(reply.text)
        self.assertTrue(any("boom" in e for e in kernel.plugin_errors))

    def test_kernel_is_deterministic(self):
        a = make_kernel("det-a")
        b = make_kernel("det-b")
        event = ("今天例会上我的方案被否决了。", "例会", Affect(valence=-0.7, arousal=0.6, uncertainty=0.5))
        for kernel in (a, b):
            kernel.step(event[0], scene=event[1], observed_affect=event[2])
        self.assertEqual(
            a.snapshot()["session_state_hash"],
            b.snapshot()["session_state_hash"],
        )


if __name__ == "__main__":
    unittest.main()

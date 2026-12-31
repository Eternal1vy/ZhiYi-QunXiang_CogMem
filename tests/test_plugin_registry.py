from __future__ import annotations

import unittest

from cogmem.kernel import PluginManifest, PluginRegistry


class Hooks:
    def pre_appraisal(self, ctx):
        return None

    def post_retrieval(self, ctx, result):
        return result

    def pre_belief(self, ctx):
        return None

    def post_turn(self, ctx):
        return None


class PluginRegistryTests(unittest.TestCase):
    def test_register_and_duplicate(self):
        reg = PluginRegistry()
        reg.register(PluginManifest(name="a", state_namespace="a"), Hooks())
        self.assertEqual(len(reg), 1)
        with self.assertRaises(ValueError):
            reg.register(PluginManifest(name="a"), Hooks())

    def test_namespace_conflict(self):
        reg = PluginRegistry()
        reg.register(PluginManifest(name="a", state_namespace="shared"), Hooks())
        with self.assertRaises(ValueError):
            reg.register(PluginManifest(name="b", state_namespace="shared"), Hooks())

    def test_kernel_version_mismatch(self):
        reg = PluginRegistry(kernel_version="1.0")
        with self.assertRaises(ValueError):
            reg.register(PluginManifest(name="a", compatible_kernel="2.0"), Hooks())

    def test_hooks_are_exposed(self):
        reg = PluginRegistry()
        reg.register(PluginManifest(name="a"), Hooks())
        self.assertEqual(len(reg.hooks()), 1)

    def test_priority_and_enable_disable(self):
        reg = PluginRegistry()
        reg.register(PluginManifest(name="late", priority=20), Hooks())
        reg.register(PluginManifest(name="early", priority=10), Hooks())
        self.assertEqual([m.name for m in reg.manifests()], ["late", "early"])
        self.assertEqual(len(reg.hooks()), 2)
        reg.disable("late")
        self.assertEqual(len(reg.hooks()), 1)
        reg.enable("late")
        self.assertEqual(len(reg.hooks()), 2)


if __name__ == "__main__":
    unittest.main()

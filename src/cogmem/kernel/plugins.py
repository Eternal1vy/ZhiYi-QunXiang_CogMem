"""Minimal plugin registry with version/namespace conflict checks.

This is deliberately small: it validates manifests and exposes hooks; it does
not sandbox arbitrary Python.  A registry entry is expected to be a
``TurnHooks`` implementation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .types import TurnHooks

KERNEL_VERSION = "1.0"


@dataclass(frozen=True)
class PluginManifest:
    name: str
    version: str = "0.1.0"
    hooks: tuple[str, ...] = ("pre_appraisal", "post_retrieval", "pre_belief", "post_turn")
    state_namespace: str = ""
    compatible_kernel: str = "1.0"
    plugin_schema_version: str = "1.0"
    priority: int = 100
    description: str = ""


@dataclass
class RegisteredPlugin:
    manifest: PluginManifest
    plugin: TurnHooks


class PluginRegistry:
    def __init__(self, kernel_version: str = KERNEL_VERSION) -> None:
        self.kernel_version = kernel_version
        self._plugins: dict[str, RegisteredPlugin] = {}
        self._namespaces: dict[str, str] = {}
        self._enabled: set[str] = set()

    def register(self, manifest: PluginManifest, plugin: TurnHooks) -> None:
        if not manifest.name:
            raise ValueError("plugin name is required")
        for hook_name in manifest.hooks:
            if not hasattr(plugin, hook_name):
                raise ValueError(
                    f"plugin {manifest.name} declares hook {hook_name!r} but does not implement it"
                )
        if manifest.name in self._plugins:
            raise ValueError(f"duplicate plugin name: {manifest.name}")
        if manifest.compatible_kernel != self.kernel_version:
            raise ValueError(
                f"plugin {manifest.name} requires kernel {manifest.compatible_kernel}, "
                f"current {self.kernel_version}"
            )
        if manifest.state_namespace:
            owner = self._namespaces.get(manifest.state_namespace)
            if owner is not None:
                raise ValueError(
                    f"state namespace {manifest.state_namespace!r} already used by {owner}"
                )
            self._namespaces[manifest.state_namespace] = manifest.name
        self._plugins[manifest.name] = RegisteredPlugin(manifest, plugin)
        self._enabled.add(manifest.name)

    def bindings(self) -> list[tuple[str, TurnHooks]]:
        entries = [
            (name, entry.plugin, entry.manifest.priority)
            for name, entry in self._plugins.items()
            if name in self._enabled
        ]
        entries.sort(key=lambda item: (item[2], item[0]))
        return [(name, plugin) for name, plugin, _ in entries]

    def hooks(self) -> list[TurnHooks]:
        return [plugin for _, plugin in self.bindings()]

    def enable(self, name: str) -> None:
        if name not in self._plugins:
            raise KeyError(name)
        self._enabled.add(name)

    def disable(self, name: str) -> None:
        if name not in self._plugins:
            raise KeyError(name)
        self._enabled.discard(name)

    def schema_versions(self) -> dict[str, str]:
        return {
            name: entry.manifest.plugin_schema_version
            for name, entry in self._plugins.items()
            if name in self._enabled
        }

    def manifests(self) -> list[PluginManifest]:
        return [entry.manifest for entry in self._plugins.values()]

    def get(self, name: str) -> RegisteredPlugin:
        return self._plugins[name]

    def __len__(self) -> int:
        return len(self._plugins)

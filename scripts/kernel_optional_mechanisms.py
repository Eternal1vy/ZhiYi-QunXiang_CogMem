"""Smoke experiments for optional mechanisms: beta, peak-end, conflict, graph, temperature noise."""

from __future__ import annotations

import csv
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cogmem.clock import ManualClock
from cogmem.core import CoreConfig
from cogmem.embeddings import HashingEmbedder
from cogmem.kernel import Kernel
from cogmem.llm import MockLLM
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile
from cogmem.types import Affect

START = datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)
OUT = ROOT / "runs" / "kernel_causal" / "optional.csv"


def config(**overrides):
    cfg = CoreConfig().to_app_config()
    sections = {}
    for key, value in overrides.items():
        section, field = key.split("__")
        sections.setdefault(section, {})[field] = value
    for section, updates in sections.items():
        current = getattr(cfg, section)
        cfg = cfg.model_copy(update={section: current.model_copy(update=updates)})
    return cfg


def make_kernel(seed: int, cfg) -> Kernel:
    p = make_profile("balanced")
    return Kernel(
        p.personality,
        app_config=cfg,
        store=SQLiteStore(":memory:"),
        embedder=HashingEmbedder(64),
        llm=MockLLM(),
        clock=ManualClock(START),
        agent_id=f"opt-{seed}",
        seed=seed,
    )


def main() -> None:
    rows = []
    # beta_va: high arousal should change delta_v
    for beta in (0.0, 0.28):
        for seed in range(12):
            k = make_kernel(seed, config(affect__beta_va=beta))
            before = k.state.valence
            r = k.step("你被最信任的人背叛了。", observed_affect=Affect(valence=-0.8, arousal=1.0, uncertainty=0.6))
            rows.append({"experiment": "beta", "condition": beta, "seed": seed, "value": r.affect.valence - before})
            k.store.close()

    # peak-end gain: importance should increase
    for gain in (0.0, 0.4):
        for seed in range(12):
            k = make_kernel(seed, config(trace__peak_end_gain=gain))
            k.step("例会上我被当众羞辱，最后所有人沉默。", observed_affect=Affect(valence=-0.9, arousal=0.9, uncertainty=0.7))
            mem = k.store.get(k.last_memory_id)
            rows.append({"experiment": "peak_end", "condition": gain, "seed": seed, "value": mem.importance})
            k.store.close()

    # conflict sensitisation: count accommodated updates over conflicting turns
    for enabled in (False, True):
        for seed in range(6):
            cfg = config(
                schema_cfg__sensitization=0.18 if enabled else 0.0,
                schema_cfg__conflict_patience=2 if enabled else 999,
                schema_cfg__accommodation_boost=0.55 if enabled else 0.0,
            )
            k = make_kernel(seed, cfg)
            count = 0
            for text in (
                "你被最信任的人背叛了。",
                "朋友一直支持你，很可靠。",
                "你被最信任的人背叛了。",
                "朋友一直支持你，很可靠。",
            ):
                k.step(text, observed_affect=Affect(valence=-0.8, arousal=0.8, uncertainty=0.7))
                if k.last_main_schema and k.last_main_schema.accommodated:
                    count += 1
            rows.append({"experiment": "conflict", "condition": enabled, "seed": seed, "value": count})
            k.store.close()

    # graph dynamics: edge entropy/mean weight
    for enabled in (False, True):
        for seed in range(12):
            cfg = config(
                schema_cfg__graph_lr=0.2 if enabled else 0.0,
                schema_cfg__graph_edge_decay=0.92 if enabled else 1.0,
                schema_cfg__graph_prune=0.1 if enabled else 0.0,
            )
            k = make_kernel(seed, cfg)
            for text in ("你被最信任的人背叛了。", "朋友一直支持你。", "你被最信任的人背叛了。"):
                k.step(text, observed_affect=Affect(valence=-0.7, arousal=0.7, uncertainty=0.6))
            topo = k.graph.topology()
            rows.append({"experiment": "graph", "condition": enabled, "seed": seed, "value": topo["mean_weight"]})
            k.store.close()

    # temperature noise: same state, noisy vs deterministic temperature
    for noise in (0.0, 0.15):
        for seed in range(12):
            k = make_kernel(seed, config(affect__temperature_noise=noise))
            r = k.step("今天有点累。", observed_affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3))
            rows.append({"experiment": "temp_noise", "condition": noise, "seed": seed, "value": r.temperature})
            k.store.close()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    for exp in ("beta", "peak_end", "conflict", "graph", "temp_noise"):
        for condition in sorted({r["condition"] for r in rows if r["experiment"] == exp}):
            s = [r for r in rows if r["experiment"] == exp and r["condition"] == condition]
            print(exp, condition, round(statistics.fmean(float(r["value"]) for r in s), 4))
    print("wrote", OUT)


if __name__ == "__main__":
    main()

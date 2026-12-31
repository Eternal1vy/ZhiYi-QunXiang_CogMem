"""Run from the folder containing plugins with python -m plugins.motivated_reasoning.run_experiment."""

import csv
import json
from datetime import datetime, timezone
from itertools import product
from pathlib import Path
from statistics import mean

from cogmem.clock import ManualClock
from cogmem.kernel import Kernel, PluginRegistry
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile
from cogmem.types import Affect

from .plugin import evidence_tag, read_claim, register

HERE = Path(__file__).resolve().parent


def trial(cfg, seed, stimulus, direction, confidence, model):
    beta, gain = cfg["models"][model]
    registry = PluginRegistry()
    register(
        registry,
        initial_belief=cfg["initial_belief"],
        confidence=confidence,
        beta=beta,
        emotion_gain=gain,
    )
    clock = ManualClock(datetime(2026, 1, 1, tzinfo=timezone.utc))
    store = SQLiteStore(":memory:")
    agent = Kernel(
        make_profile("balanced").personality,
        plugin_registry=registry,
        store=store,
        clock=clock,
        seed=seed,
    )
    v, a, u = cfg["stimuli"][stimulus]
    affect = Affect(valence=v, arousal=a, uncertainty=u)
    e = cfg["evidence"][direction]
    tag = evidence_tag("closure", e)
    event = "周五图书馆闭馆。" if e > 0 else "周五图书馆照常开放。"
    reversal = cfg["rounds"] + 1
    try:
        for t in range(1, cfg["rounds"] + 1):
            clock.advance(hours=1)
            agent.step(event, tags=[tag], observed_affect=affect)
            claim = read_claim(agent, "closure")
            if agent.hooks.errors or not claim or claim["exposure_count"] != t:
                raise RuntimeError((agent.hooks.errors, claim))
            if t == 1:
                first = claim
            if claim["belief"] * cfg["initial_belief"] < 0:
                reversal = min(reversal, t)
        return dict(
            first_weight=first["weight"],
            first_movement=abs(first["step"]),
            reversal_round=reversal,
            final_belief=claim["belief"],
        )
    finally:
        store.close()


def comparisons(cfg):
    for stim, direction, c in product(
        cfg["stimuli"], cfg["evidence"], cfg["confidence"]
    ):
        runs = {
            m: [trial(cfg, s, stim, direction, c, m) for s in cfg["seeds"]]
            for m in cfg["models"]
        }
        for control, treatment in [
            ("baseline", "mr"),
            ("mr", "full"),
            ("baseline", "full"),
        ]:
            for metric in runs[control][0]:
                if direction == "aligned" and metric == "reversal_round":
                    continue
                x = [r[metric] for r in runs[control]]
                y = [r[metric] for r in runs[treatment]]
                diff = [b - a for a, b in zip(x, y)]
                sign = -1 if metric in ("first_weight", "first_movement") else 1
                yield dict(
                    stimulus=stim,
                    direction=direction,
                    confidence=c,
                    comparison=f"{treatment}-{control}",
                    metric=metric,
                    control=round(mean(x), 8),
                    treatment=round(mean(y), 8),
                    paired_delta=round(mean(diff), 8),
                    wins=sum(sign * d > 1e-10 for d in diff),
                    ties=sum(abs(d) <= 1e-10 for d in diff),
                    n=len(diff),
                    censored_control=sum(t > cfg["rounds"] for t in x),
                    censored_treatment=sum(t > cfg["rounds"] for t in y),
                )


def main():
    cfg = json.loads((HERE / "scenario.yaml").read_text(encoding="utf-8"))
    rows = list(comparisons(cfg))
    with (HERE / "results.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        if row["metric"] == "reversal_round" and row["comparison"] == "full-mr":
            print(row)
    print(f"Saved {len(rows)} comparisons to {HERE / 'results.csv'}")


if __name__ == "__main__":
    main()

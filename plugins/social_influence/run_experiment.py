"""Paired trials with the same group text and model seeds."""

import csv
import json
from pathlib import Path
from statistics import mean

from cogmem.types import Affect

from .__main__ import build, group
from .plugin import receive

HERE = Path(__file__).resolve().parent


def trial(seed, initial, rounds, yes, valence=0.0, arousal=0.2, **options):
    agent = build(seed, initial_belief=initial, **options)
    try:
        affect = Affect(valence=valence, arousal=arousal)
        values = []
        for _ in range(rounds):
            agent.clock.advance(hours=1)
            values.append(receive(agent, group(yes), observed_affect=affect)["belief"])
        return values
    finally:
        agent.store.close()


def main():
    cfg = json.loads((HERE / "scenario.yaml").read_text(encoding="utf-8"))
    runs = {
        name: [
            trial(s, cfg["initial_belief"], cfg["rounds"], **params)
            for s in cfg["seeds"]
        ]
        for name, params in cfg["cases"].items()
    }
    with (HERE / "results.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "case",
                "control",
                "round",
                "mean_belief",
                "control_belief",
                "paired_delta",
                "wins",
                "ties",
                "n",
            ]
        )
        for a, b in cfg["pairs"]:
            for i in range(cfg["rounds"]):
                x, y = ([r[i] for r in runs[name]] for name in (a, b))
                delta = [u - v for u, v in zip(x, y, strict=True)]
                row = [
                    a,
                    b,
                    i + 1,
                    round(mean(x), 8),
                    round(mean(y), 8),
                    round(mean(delta), 8),
                    sum(d > 1e-10 for d in delta),
                    sum(abs(d) <= 1e-10 for d in delta),
                    len(delta),
                ]
                w.writerow(row)
                if i == cfg["rounds"] - 1:
                    print(*row)


if __name__ == "__main__":
    main()

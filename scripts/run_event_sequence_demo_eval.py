"""Seed-0 snapshot evaluation of an event-sequence arm for demo adoption review.

    PYTHONPATH=src python scripts/run_event_sequence_demo_eval.py --arm seq_k10 --seed 0
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from run_event_sequence_ignition import ARMS, BASE
from run_smartwatch_p1 import run

OUT = Path(__file__).resolve().parents[1] / "runs" / "social_eval"
PUBLIC_VISIBILITY = ("public", "media", "post")
METRIC_KEYS = (
    "mean_initial_belief",
    "mean_final_belief",
    "max_final_belief",
    "p90_final_belief",
    "mean_peak_belief",
    "t50",
    "t50_04",
    "t50_05",
    "t50_06",
    "disabled_final",
    "trust_company_final",
    "expressions",
    "public_expressions",
    "public_records",
    "trace",
)


def evaluate(arm: str, seed: int, rounds: int | None = None) -> dict:
    cfg = {**BASE, **ARMS[arm], "collect_snapshots": True}
    if rounds is not None:
        cfg["rounds"] = rounds
    result = run("none", seed, **cfg)
    snaps = result["snapshots"]
    trajectory = []
    for snap in snaps:
        agents = snap["agents"]
        beliefs = [a["belief"] for a in agents]
        by_group: dict[str, list[dict]] = {}
        for a in agents:
            by_group.setdefault(a["group_id"], []).append(a)
        trajectory.append(
            {
                "round": snap["round"],
                "mean": round(sum(beliefs) / len(beliefs), 4),
                "pen6": round(sum(b >= 0.6 for b in beliefs) / len(beliefs), 4),
                "disabled": sum(1 for a in agents if a["behavior"] == "disabled"),
                "public_expr_cum": sum(
                    1 for e in snap["expressions"] if e["visibility"] in PUBLIC_VISIBILITY
                ),
                "group_mean": {
                    g: round(sum(a["belief"] for a in members) / len(members), 4)
                    for g, members in sorted(by_group.items())
                },
            }
        )
    final_by_group: dict[str, list[dict]] = {}
    for a in snaps[-1]["agents"]:
        final_by_group.setdefault(a["group_id"], []).append(a)
    group_final = {
        g: {
            "n": len(members),
            "belief": round(sum(a["belief"] for a in members) / len(members), 4),
            "disabled": sum(1 for a in members if a["behavior"] == "disabled"),
            "trust": round(sum(a["trust_in_company"] for a in members) / len(members), 4),
        }
        for g, members in sorted(final_by_group.items())
    }
    return {
        "arm": arm,
        "seed": seed,
        "metrics": {k: result["metrics"][k] for k in METRIC_KEYS},
        "group_final": group_final,
        "trajectory": trajectory,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="seq_k10")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--rounds", type=int, default=0, help="override rounds (smoke only)")
    ap.add_argument("--out", default="", help="output path (default: k10 demo eval json)")
    args = ap.parse_args()
    if args.arm not in ARMS:
        raise SystemExit(f"unknown arm: {args.arm} (choose from {sorted(ARMS)})")
    payload = evaluate(args.arm, args.seed, args.rounds or None)
    path = Path(args.out) if args.out else OUT / "event_sequence_k10_seed0_demo_eval.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload["metrics"], ensure_ascii=False))
    print(f"wrote {path}")


if __name__ == "__main__":
    main()

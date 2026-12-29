"""Micro-macro coupling x selective exposure (2x2), true seeds 0-19.

All four cells use the B x 6 @ .85 synthetic seed and the demo-treatment base
config (50 agents / 30 rounds / peer_pressure 0 / public_rate .20).  Cells:
coupling 0/1 x selective 0/1.  Output overwrites runs/social_eval/coupling_selective.json
(the pre-2026-12-27 file was pseudo-seed: every seed row was a copy of seed 0).
Seeds 0-4 reproduce the 5-seed run exactly; seeds 5-19 are new.

    PYTHONPATH=src python scripts/run_coupling_selective.py --workers 8
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from run_smartwatch_p1 import run

OUT = Path(__file__).resolve().parents[1] / "runs" / "social_eval"
COUPLINGS = (0.0, 1.0)
SELECTIVE = (0.0, 1.0)
SEEDS = tuple(range(20))


def _job(args: tuple[float, float, int]) -> dict:
    coupling, selective, seed = args
    return {
        "coupling": coupling,
        "selective": selective,
        "seed": seed,
        **run(
            "none",
            seed,
            rounds=30,
            scale=2,
            collect_snapshots=False,
            seed_group="B",
            seed_count=6,
            seed_belief=0.85,
            peer_pressure=0.0,
            selective_exposure=selective,
            base_public_rate=0.20,
            micro_macro_coupling=coupling,
        )["metrics"],
    }


def summarize(rows: list[dict]) -> dict:
    rows = sorted(rows, key=lambda r: r["seed"])
    n = len(rows)
    return {
        "n": n,
        "final": round(sum(r["mean_final_belief"] for r in rows) / n, 6),
        "final_by_seed": [round(r["mean_final_belief"], 6) for r in rows],
        "max": round(sum(r["max_final_belief"] for r in rows) / n, 6),
        "p90": round(sum(r["p90_final_belief"] for r in rows) / n, 6),
        "peak": round(sum(r["mean_peak_belief"] for r in rows) / n, 6),
        "cascade_rate": round(sum(1 for r in rows if r["t50"] is not None) / n, 6),
        "t50": [r["t50"] for r in rows],
        "t50_04": [r["t50_04"] for r in rows],
        "t50_05": [r["t50_05"] for r in rows],
        "t50_06": [r["t50_06"] for r in rows],
        "disabled": round(sum(r["disabled_final"] for r in rows) / n, 2),
        "public": round(sum(r["public_expressions"] for r in rows) / n, 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()

    jobs = [(c, s, seed) for c in COUPLINGS for s in SELECTIVE for seed in SEEDS]
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(_job, job) for job in jobs]
        for done, fut in enumerate(as_completed(futures), 1):
            row = fut.result()
            rows.append(row)
            print(
                f"[{done}/{len(jobs)}] c={row['coupling']:.0f} s={row['selective']:.0f} seed={row['seed']:2d} "
                f"final={row['mean_final_belief']:.3f} t50={row['t50']} dis={row['disabled_final']} pub={row['public_expressions']}",
                flush=True,
            )
    rows.sort(key=lambda r: (r["coupling"], r["selective"], r["seed"]))
    grouped = {
        f"coupling_{c:.1f}_selective_{s:.1f}": summarize(
            [r for r in rows if r["coupling"] == c and r["selective"] == s]
        )
        for c in COUPLINGS
        for s in SELECTIVE
    }
    meta = {
        "script": "scripts/run_coupling_selective.py",
        "description": "micro_macro_coupling (0/1) x selective_exposure (0/1) 2x2, B x 6 @ .85 seed in all cells, true seeds 0-19",
        "base_config": {
            "condition": "none",
            "rounds": 30,
            "scale": 2,
            "collect_snapshots": False,
            "peer_pressure": 0.0,
            "base_public_rate": 0.20,
            "seed_group": "B",
            "seed_count": 6,
            "seed_belief": 0.85,
        },
        "arms": {
            f"coupling_{c:.1f}_selective_{s:.1f}": {
                "micro_macro_coupling": c,
                "selective_exposure": s,
            }
            for c in COUPLINGS
            for s in SELECTIVE
        },
        "seeds": list(SEEDS),
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "coupling_selective.json").write_text(
        json.dumps({"meta": meta, "results": grouped, "runs": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(grouped, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

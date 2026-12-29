"""Reference-inspired external ignition vs structural B-group ignition.

No hot search.  External modes have no high-seed agents.
"""

from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from run_smartwatch_p1 import run

OUT = Path(__file__).resolve().parents[1] / "runs" / "social_eval"
MODES = ("credible_media", "lowcred_rumor", "consent_warning", "B_group_no_selective")
SEEDS = (0, 1, 2, 3, 4)


def _job(args: tuple[str, int]) -> dict:
    mode, seed = args
    kwargs: dict[str, object] = {}
    if mode == "B_group_no_selective":
        kwargs = {"seed_group": "B", "seed_count": 6, "seed_belief": 0.85}
    else:
        kwargs = {"ignition_mode": mode}
    return {
        "mode": mode,
        "seed": seed,
        **run(
            "none",
            seed,
            rounds=30,
            scale=2,
            collect_snapshots=False,
            peer_pressure=0.0,
            selective_exposure=0.0,
            base_public_rate=0.20,
            **kwargs,
        )["metrics"],
    }


def summarize(rows: list[dict]) -> dict:
    n = len(rows)
    return {
        "n": n,
        "final": round(sum(r["mean_final_belief"] for r in rows) / n, 6),
        "max": round(sum(r["max_final_belief"] for r in rows) / n, 6),
        "p90": round(sum(r["p90_final_belief"] for r in rows) / n, 6),
        "peak": round(sum(r["mean_peak_belief"] for r in rows) / n, 6),
        "cascade_rate": round(sum(1 for r in rows if r["t50"] is not None) / n, 6),
        "t50_04": [r["t50_04"] for r in rows],
        "t50_05": [r["t50_05"] for r in rows],
        "t50_06": [r["t50_06"] for r in rows],
        "disabled": round(sum(r["disabled_final"] for r in rows) / n, 2),
        "public": round(sum(r["public_expressions"] for r in rows) / n, 2),
    }


def main() -> None:
    jobs = [(m, s) for m in MODES for s in SEEDS]
    with ProcessPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(_job, jobs))
    grouped = {m: summarize([r for r in rows if r["mode"] == m]) for m in MODES}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "external_ignition.json").write_text(
        json.dumps({"results": grouped, "runs": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(grouped, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

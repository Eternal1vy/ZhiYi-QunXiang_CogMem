"""Multi-source event sequence: alternating tech_daily / independent_lab coverage.

Same base config as the demo treatment arm but with no high-belief seed: round 1
carries e03 (tech_daily) as usual; rounds 2..k alternate independent_lab review
(even rounds, stance .8, cred .90, reach .50) and repeated tech_daily coverage
(odd rounds).  Same arms/seeds layout as run_event_sequence_ignition.py.
samecred_k* arms repeat the same sequence with independent_lab credibility .55
(equal to tech_daily) to separate source diversity from credibility.

Checkpointing: same as run_event_sequence_ignition.py -- finished rows go to
<out>.partial.jsonl and re-running the same command resumes.

    PYTHONPATH=src python scripts/run_multisource_sequence.py
    ... --arms alt_k6,alt_k8            # rerun only these arms, merge into the same file
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from run_event_sequence_ignition import BASE, SEEDS, partial_path_for, run_jobs, summarize

OUT = Path(__file__).resolve().parents[1] / "runs" / "social_eval"
ARMS: dict[str, dict] = {
    "alt_k2": {"multi_source_rounds": 2},
    "alt_k4": {"multi_source_rounds": 4},
    "alt_k6": {"multi_source_rounds": 6},
    "alt_k8": {"multi_source_rounds": 8},
    "alt_k10": {"multi_source_rounds": 10},
    # same-credibility control: independent_lab credibility .55 = tech_daily (.90 is the alt confound)
    "samecred_k6": {"multi_source_rounds": 6, "multi_source_credibility": 0.55},
    "samecred_k8": {"multi_source_rounds": 8, "multi_source_credibility": 0.55},
    "samecred_k10": {"multi_source_rounds": 10, "multi_source_credibility": 0.55},
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", default="", help="comma-separated arm names (default: all)")
    ap.add_argument("--seeds", default="", help="comma-separated seeds (default: 0-19)")
    ap.add_argument("--out", default="", help="output JSON (default: runs/social_eval/multisource_sequence.json)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--fresh", action="store_true", help="ignore an existing partial checkpoint")
    args = ap.parse_args()
    arms = [a.strip() for a in args.arms.split(",") if a.strip()] or list(ARMS)
    unknown = [a for a in arms if a not in ARMS]
    if unknown:
        raise SystemExit(f"unknown arms: {unknown}")
    seeds = [int(s) for s in args.seeds.split(",") if s.strip()] or list(SEEDS)

    path = Path(args.out) if args.out else OUT / "multisource_sequence.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    kept_runs = [r for r in old.get("runs", []) if r.get("arm") not in arms]

    rows = run_jobs(
        arms,
        {a: {**BASE, **ARMS[a]} for a in arms},
        seeds,
        workers=args.workers,
        partial_path=partial_path_for(path),
        fresh=args.fresh,
    )

    all_runs = kept_runs + rows
    order = [a for a in ARMS if any(r["arm"] == a for r in all_runs)]
    grouped = {
        a: summarize([r for r in all_runs if r["arm"] == a])
        for a in order
    }
    meta = {
        "script": "scripts/run_multisource_sequence.py",
        "description": "multi-source event sequence (tech_daily e03 odd rounds, independent_lab review even rounds, 1..k, no synthetic seed); samecred_* = same but independent_lab credibility .55 (equal to tech_daily)",
        "base_config": BASE,
        "arms": {a: ARMS[a] for a in order},
        "seeds": sorted({r["seed"] for r in all_runs}),
        "seeds_by_arm": {
            a: sorted(r["seed"] for r in all_runs if r["arm"] == a) for a in order
        },
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"meta": meta, "results": grouped, "runs": all_runs}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    partial_path_for(path).unlink(missing_ok=True)
    print(json.dumps(grouped, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

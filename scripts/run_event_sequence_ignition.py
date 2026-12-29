"""Event-sequence ignition: can repeated coverage replace the synthetic B-group seed?

Same config as the demo treatment arm (50 agents, 30 rounds, coupling 1.0,
selective exposure 1.0, public_rate .20) but with no high-belief seed: the media
story (e03) is re-published on rounds 2..k, so the exposure runs from round 1
through round k.  Control: seed_B6 = current demo treatment (B group 6 @ .85).

SEEDS = 0-19; arms not rerun keep whatever seeds are already in the file
(meta.seeds_by_arm records the seeds present per arm).

Checkpointing: every finished (arm, seed) row is appended to
<out>.partial.jsonl as it completes.  Re-running the same command resumes an
interrupted batch (finished rows are skipped); --fresh discards the checkpoint.

    PYTHONPATH=src python scripts/run_event_sequence_ignition.py
    ... --arms seq_k3,seq_k8            # rerun only these arms, merge into the same file
    ... --arms seq_k8 --seeds 0,1 --out /tmp/smoke.json   # smoke subset elsewhere
"""

from __future__ import annotations

import argparse
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from run_smartwatch_p1 import run

OUT = Path(__file__).resolve().parents[1] / "runs" / "social_eval"
SEEDS = tuple(range(20))
BASE = {
    "rounds": 30,
    "scale": 2,
    "collect_snapshots": False,
    "peer_pressure": 0.0,
    "base_public_rate": 0.20,
    "micro_macro_coupling": 1.0,
    "selective_exposure": 1.0,
}
ARMS: dict[str, dict] = {
    "seed_B6": {"seed_group": "B", "seed_count": 6, "seed_belief": 0.85},
    "seq_k1": {"media_repetition": 1},
    "seq_k2": {"media_repetition": 2},
    "seq_k3": {"media_repetition": 3},
    "seq_k4": {"media_repetition": 4},
    "seq_k6": {"media_repetition": 6},
    "seq_k8": {"media_repetition": 8},
    "seq_k10": {"media_repetition": 10},
    "seq_k12": {"media_repetition": 12},
    "seq_k14": {"media_repetition": 14},
    "seq_k16": {"media_repetition": 16},
    "seq_k20": {"media_repetition": 20},
    # single-source with e03 credibility raised .55 -> .90 (isolates credibility from source diversity)
    "seq_cred90_k8": {"media_repetition": 8, "story_credibility": 0.90},
    "seq_cred90_k10": {"media_repetition": 10, "story_credibility": 0.90},
}


def _execute(arm: str, seed: int, kwargs: dict) -> dict:
    return {"arm": arm, "seed": seed, **run("none", seed, **kwargs)["metrics"]}


def _cfg_fingerprint(kwargs: dict) -> str:
    blob = json.dumps(kwargs, sort_keys=True).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:16]


def partial_path_for(out: Path) -> Path:
    return out.with_name(out.stem + ".partial.jsonl")


def run_jobs(
    arms: list[str],
    kwargs_by_arm: dict[str, dict],
    seeds: list[int],
    *,
    workers: int,
    partial_path: Path,
    fresh: bool = False,
) -> list[dict]:
    """Run (arm, seed) jobs, checkpointing each finished row to a JSONL file.

    Rows already present for the same (arm, seed) and the same config
    fingerprint are reused, so re-running the same command resumes an
    interrupted batch.  A torn last line (abrupt stop mid-write) is ignored.
    """
    fingerprints = {a: _cfg_fingerprint(kwargs_by_arm[a]) for a in arms}
    seed_set = set(seeds)
    done: dict[tuple[str, int], dict] = {}
    if partial_path.exists() and not fresh:
        for line in partial_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            arm, seed = rec.get("arm"), rec.get("seed")
            if arm in fingerprints and rec.get("_cfg") == fingerprints[arm] and seed in seed_set:
                done[(arm, seed)] = rec
    todo = [(a, s) for a in arms for s in seeds if (a, s) not in done]
    total = len(done) + len(todo)
    print(f"resume: {len(done)} done, {len(todo)} to run (partial={partial_path.name})", flush=True)
    rows = list(done.values())
    if todo:
        partial_path.parent.mkdir(parents=True, exist_ok=True)
        with partial_path.open("a", encoding="utf-8") as pf, ProcessPoolExecutor(
            max_workers=max(1, workers)
        ) as pool:
            futures = {
                pool.submit(_execute, a, s, kwargs_by_arm[a]): (a, s) for a, s in todo
            }
            for i, fut in enumerate(as_completed(futures), 1):
                row = fut.result()
                row["_cfg"] = fingerprints[row["arm"]]
                pf.write(json.dumps(row, ensure_ascii=False) + "\n")
                pf.flush()
                rows.append(row)
                print(
                    f"[{len(done) + i}/{total}] {row['arm']} seed={row['seed']} "
                    f"final={row['mean_final_belief']:.3f} t50={row['t50']} "
                    f"dis={row['disabled_final']} pub={row['public_expressions']}",
                    flush=True,
                )
    clean = [{k: v for k, v in r.items() if k != "_cfg"} for r in rows]
    clean.sort(key=lambda r: (r["arm"], r["seed"]))
    return clean


def summarize(rows: list[dict]) -> dict:
    rows = sorted(rows, key=lambda r: r["seed"])
    n = len(rows)
    return {
        "n": n,
        "final": round(sum(r["mean_final_belief"] for r in rows) / n, 6),
        "final_by_seed": [round(r["mean_final_belief"], 3) for r in rows],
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
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", default="", help="comma-separated arm names (default: all)")
    ap.add_argument("--seeds", default="", help="comma-separated seeds (default: 0-19)")
    ap.add_argument("--out", default="", help="output JSON (default: runs/social_eval/event_sequence_ignition.json)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--fresh", action="store_true", help="ignore an existing partial checkpoint")
    args = ap.parse_args()
    arms = [a.strip() for a in args.arms.split(",") if a.strip()] or list(ARMS)
    unknown = [a for a in arms if a not in ARMS]
    if unknown:
        raise SystemExit(f"unknown arms: {unknown}")
    seeds = [int(s) for s in args.seeds.split(",") if s.strip()] or list(SEEDS)

    path = Path(args.out) if args.out else OUT / "event_sequence_ignition.json"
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
        "script": "scripts/run_event_sequence_ignition.py",
        "description": "event-sequence ignition (e03 re-published rounds 1..k, no synthetic seed) vs seed_B6; seq_cred90_* = same story with e03 credibility .90",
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

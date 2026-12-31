"""PHEME/RumourEval SDQC distribution alignment for the 50-agent demo arms.

The existing ``pheme_alignment.json`` is the 25-agent / 20-round calibration
run. This script performs the same distributional check on the 50-agent /
30-round Unity demo snapshots (seed 0).
"""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs" / "social_eval"
STREAM = ROOT / "unity_viewer" / "Assets" / "StreamingAssets"
REFERENCE = OUT / "pheme_alignment.json"
LABELS = ("Support", "Deny", "Query", "Comment")

ARMS = {
    "baseline": "demo_baseline_rounds.json",
    "treatment": "demo_treatment_rounds.json",
    "debunk": "demo_measures_debunk_rounds.json",
    "prebunk": "demo_measures_prebunk_rounds.json",
}


def js_divergence(p: dict[str, float], q: dict[str, float]) -> float:
    pv = [float(p.get(label, 0.0)) for label in LABELS]
    qv = [float(q.get(label, 0.0)) for label in LABELS]
    sp, sq = sum(pv), sum(qv)
    if sp == 0 or sq == 0:
        return 1.0
    pv = [x / sp for x in pv]
    qv = [x / sq for x in qv]
    m = [(a + b) / 2 for a, b in zip(pv, qv)]

    def kl(a, b):
        return sum(x * math.log(x / y, 2) for x, y in zip(a, b) if x > 0)

    return round(0.5 * kl(pv, m) + 0.5 * kl(qv, m), 6)


def distribution(rows: list[dict]) -> tuple[dict[str, float], dict[str, int], int]:
    counts = Counter(row.get("sdqc", "Comment") for row in rows)
    n = sum(counts.values())
    dist = {
        label: round(counts.get(label, 0) / n, 6) if n else 0.0
        for label in LABELS
    }
    return dist, dict(counts), n


def summarize(rows: list[dict]) -> dict:
    public = [
        row for row in rows
        if row.get("visibility") in ("public", "media", "post")
    ]
    dist, counts, n = distribution(public)
    phases = {}
    for name, lo, hi in (("early", 1, 2), ("mid", 3, 4), ("late", 5, 10**6)):
        subset = [row for row in public if lo <= int(row.get("round", 0)) <= hi]
        phase_dist, phase_counts, phase_n = distribution(subset)
        phases[name] = {
            "n": phase_n,
            "label_counts": phase_counts,
            "distribution": phase_dist,
        }
    return {
        "n": n,
        "label_counts": counts,
        "distribution": dist,
        "by_phase": phases,
    }


def main() -> None:
    reference = json.loads(REFERENCE.read_text(encoding="utf-8"))["pheme_reference"]
    ref_dist = reference["distribution"]
    result = {
        "config": {
            "agents": 50,
            "rounds": 30,
            "seed": 0,
            "arms": list(ARMS),
            "note": "Unity demo arms; baseline has no B seed and selective_exposure=0; "
                    "treatment/debunk/prebunk use B-group synthetic ignition and selective_exposure=1.",
        },
        "pheme_reference": {
            "source": reference["source"],
            "n": reference["n"],
            "distribution": ref_dist,
        },
        "arms": {},
    }
    for arm, filename in ARMS.items():
        snapshots = json.loads((STREAM / filename).read_text(encoding="utf-8"))
        rows = snapshots[-1]["expressions"]
        item = summarize(rows)
        item["js_divergence"] = {
            "overall": js_divergence(item["distribution"], ref_dist),
            "phases": {
                phase: js_divergence(
                    item["by_phase"][phase]["distribution"],
                    reference["by_phase"][phase]["distribution"],
                )
                if item["by_phase"][phase]["n"] else None
                for phase in ("early", "mid", "late")
            },
        }
        result["arms"][arm] = item
    (OUT / "pheme_alignment_demo50.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({
        arm: {
            "n": item["n"],
            "distribution": item["distribution"],
            "js": item["js_divergence"]["overall"],
        }
        for arm, item in result["arms"].items()
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

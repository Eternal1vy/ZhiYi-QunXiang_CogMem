"""P1 experiment for the smartwatch Privacy-rumour scenario (none / debunk / prebunk x 5 seeds).

``run`` is the generic scenario runner (scripts/scenario_runner.py, default pack =
scenarios/packs/smartwatch_privacy.json); it is re-exported here so the other experiment scripts
keep importing it from this module unchanged.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from scenario_runner import run  # noqa: E402,F401  (re-export)

OUT = ROOT / "runs" / "social_eval"
SEEDS = range(5)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    for condition in ("none", "debunk", "prebunk"):
        for seed in SEEDS:
            results.append(run(condition, seed))

    by_condition = {
        c: [r for r in results if r["metrics"]["condition"] == c]
        for c in ("none", "debunk", "prebunk")
    }
    summary = {}
    for condition, rows in by_condition.items():
        summary[condition] = {
            "n": len(rows),
            "mean_final_belief": round(
                sum(r["metrics"]["mean_final_belief"] for r in rows) / len(rows), 6
            ),
            "mean_peak_belief": round(
                sum(r["metrics"]["mean_peak_belief"] for r in rows) / len(rows), 6
            ),
            "disabled_final": round(
                sum(r["metrics"]["disabled_final"] for r in rows) / len(rows), 2
            ),
            "trust_company_final": round(
                sum(r["metrics"]["trust_company_final"] for r in rows) / len(rows), 6
            ),
            "t50_values": [r["metrics"]["t50"] for r in rows],
            "half_life_values": [r["metrics"]["half_life"] for r in rows],
            "expressions": sum(r["metrics"]["expressions"] for r in rows),
            "public_expressions": round(
                sum(r["metrics"]["public_expressions"] for r in rows) / len(rows), 2
            ),
        }

    mean_final = {
        condition: sum(
            r["metrics"]["mean_final_belief"] for r in rows
        ) / len(rows)
        for condition, rows in by_condition.items()
    }
    summary["efficacy"] = {
        "debunk_vs_none": round(mean_final["debunk"] - mean_final["none"], 6),
        "prebunk_vs_none": round(mean_final["prebunk"] - mean_final["none"], 6),
        "note": "mean final belief difference across seeds; negative means belief reduction",
    }

    # One representative replay for Unity.
    demo = by_condition["debunk"][0]
    demo_snapshot = demo["snapshot"]
    (OUT / "smartwatch_debunk_seed0.json").write_text(
        json.dumps(demo_snapshot, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    (OUT / "smartwatch_debunk_seed0_rounds.json").write_text(
        json.dumps(demo["snapshots"], ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    (OUT / "smartwatch_series.json").write_text(
        json.dumps(
            {
                c: [r["series"] for r in rows] for c, rows in by_condition.items()
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (OUT / "smartwatch_expressions.json").write_text(
        json.dumps(
            {c: [r["expressions"] for r in rows] for c, rows in by_condition.items()},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (OUT / "smartwatch_metrics.json").write_text(
        json.dumps(
            {
                "summary": summary,
                "runs": [r["metrics"] for r in results],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

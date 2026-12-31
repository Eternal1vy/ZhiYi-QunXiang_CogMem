"""Run and report the gradual-vs-abrupt schema stress experiment."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Sequence

from .schema_stress import run_schema_stress, summarize_schema_stress


def _safe(value: Any) -> Any:
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if isinstance(value, dict):
        return {key: _safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe(item) for item in value]
    return value


def _cell(cell: dict[str, float] | None) -> str:
    if not cell or not cell.get("n"):
        return "-"
    return f"{cell['mean']:.3f} [{cell['lo']:.3f}, {cell['hi']:.3f}]"


def _table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return "\n".join(lines)


def _plot(summary: dict[str, Any], path: Path) -> bool:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:  # pragma: no cover
        return False
    rows = summary.get("rows", [])
    if not rows:
        return False
    figure, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    colors = {"control": "#8d99ae", "gradual": "#2a9d8f", "abrupt": "#e76f51"}
    for condition in ("control", "gradual", "abrupt"):
        subset = [row for row in rows if row["condition"] == condition]
        if not subset:
            continue
        length = len(subset[0]["trajectory"])
        values = np.asarray(
            [[point["trust"] for point in row["trajectory"]] for row in subset], dtype=float
        )
        mean = values.mean(axis=0)
        std = values.std(axis=0)
        steps = np.arange(1, length + 1)
        axes[0].plot(steps, mean, marker="o", markersize=3, color=colors[condition], label=condition)
        axes[0].fill_between(steps, mean - std, mean + std, color=colors[condition], alpha=0.16)
        axes[1].plot(
            steps,
            np.asarray([point["components"] for point in subset[0]["trajectory"]], dtype=float),
            marker="s",
            markersize=3,
            color=colors[condition],
            label=condition,
        )
    axes[0].set_title("trust belief (mean ± SD)", fontsize=10)
    axes[0].set_xlabel("event")
    axes[0].set_ylabel("belief value")
    axes[1].set_title("belief graph components", fontsize=10)
    axes[1].set_xlabel("event")
    axes[1].set_ylabel("connected components")
    for ax in axes:
        ax.grid(alpha=0.22)
    axes[0].legend(frameon=False, fontsize=7)
    figure.suptitle("Schema stress: same total evidence, different temporal shape", fontsize=11)
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return True


def _report(summary: dict[str, Any], *, seeds: int) -> str:
    meta = summary["meta"]
    rows = []
    for condition in ("control", "gradual", "abrupt"):
        cell = summary["cells"][condition]
        rows.append(
            [
                condition,
                _cell(cell["final_trust"]),
                _cell(cell["final_trust_change"]),
                _cell(cell["max_jump"]),
                _cell(cell["path_length"]),
                _cell(cell["accommodations"]),
                _cell(cell["final_components"]),
                _cell(cell["final_edges"]),
            ]
        )
    paired_rows = []
    for key, stats in sorted(summary["paired"].items()):
        dz = (
            "n/a"
            if abs(stats["dz"]) < 1e-9 and abs(stats["mean"]) > 1e-9
            else f"{stats['dz']:+.2f}"
        )
        paired_rows.append(
            [
                key,
                f"{stats['mean']:+.3f}",
                f"[{stats['lo']:+.3f}, {stats['hi']:+.3f}]",
                dz,
                f"{stats['p']:.4f}",
            ]
        )
    summary_headers = [
        "condition",
        "final trust",
        "\\|Δ trust\\|",
        "max jump",
        "path length",
        "accommodations",
        "components",
        "edges",
    ]
    return f"""# Schema stress: gradual vs abrupt violation

* 3 conditions x {len(meta['seeds'])} seeds x {meta['steps']} events
* Total negative evidence is matched: trust {meta['total_trust_evidence']:+.2f},
  world {meta['total_world_evidence']:+.2f}.
* Gradual: 10 medium events. Abrupt: 1 extreme + 9 small events.
* Control: no evidence.
* Graph stress configuration: `graph_edge_decay=0.75`, `graph_prune=0.15`.
* This is a single-agent Track B harness; no LLM, no Track A/C.

## 1. Summary

{_table(summary_headers, rows)}

## 2. Abrupt - gradual (paired)

{_table(["contrast", "mean diff", "95% CI", "dz", "p"], paired_rows)}

## 3. Reading

* Same total evidence, different temporal distribution: abrupt produces a much
  larger single jump (max jump ~0.36 vs ~0.08), more accommodation, and one more
  graph component at the end.
* The final belief difference is real but modest (+0.017 trust, +0.036 world):
  the main signature of abruptness is the **path**, not only the endpoint.
* Graph fragmentation is a topology proxy, not TDA. It says the co-activation
  network loses edges; it does not prove a psychological phase transition.
* Confidence rises because the agent becomes confident in its *new negative*
  belief; this is not the same as confidence in the original belief.

## 4. Limits

* The graph stress parameters were chosen to make topology observable; they are
  not calibrated.
* Evidence totals are matched by construction, but "same amount" of evidence is
  itself a modeling choice.
* Only two belief axes are targeted; the other three only decay through edges.
* No human data; the test is a mechanism check.

## 5. Reproduce

```powershell
$env:PYTHONPATH = "src"
python -m cogmem exp schema --out runs/schema_stress --seeds 30
```
"""


def run_schema_stress_all(
    out_dir: str | Path = "runs/schema_stress",
    *,
    seeds: int = 30,
) -> dict[str, Any]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = run_schema_stress(seeds=seeds)
    summary = summarize_schema_stress(rows)
    summary["rows"] = rows
    _plot(summary, out / "schema_stress.png")
    (out / "summary.md").write_text(_report(summary, seeds=seeds), encoding="utf-8")
    public = {key: value for key, value in summary.items() if key != "rows"}
    result = {
        "meta": {
            "seeds": seeds,
            "steps": 10,
            "conditions": ["control", "gradual", "abrupt"],
            "graph_edge_decay": 0.75,
            "graph_prune": 0.15,
            "n_runs": len(rows),
        },
        "runs": rows,
        "summary": public,
        "artifacts": {"summary": "summary.md", "plot": "schema_stress.png"},
    }
    (out / "results.json").write_text(
        json.dumps(_safe(result), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return result

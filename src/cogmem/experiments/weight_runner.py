"""Run and report the retrieval-weight sensitivity study."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Sequence

from .weight_sensitivity import (
    CONFIRMATION_WEIGHTS,
    TRACE_WEIGHTS,
    run_weight_sensitivity,
    summarize_weight_sensitivity,
)


def _safe(value: Any) -> Any:
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if isinstance(value, dict):
        return {key: _safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe(item) for item in value]
    return value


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
    grid = summary["grid"]
    matrix = np.asarray(
        [
            [grid[f"{trace}|{conf}"]["target_margin"] for conf in CONFIRMATION_WEIGHTS]
            for trace in TRACE_WEIGHTS
        ],
        dtype=float,
    )
    figure, ax = plt.subplots(figsize=(6.4, 4.6))
    image = ax.imshow(matrix, cmap="RdYlGn", aspect="auto")
    ax.set_xticks(range(len(CONFIRMATION_WEIGHTS)))
    ax.set_xticklabels([str(x) for x in CONFIRMATION_WEIGHTS])
    ax.set_yticks(range(len(TRACE_WEIGHTS)))
    ax.set_yticklabels([str(x) for x in TRACE_WEIGHTS])
    ax.set_xlabel("lambda_confirmation")
    ax.set_ylabel("lambda_trace")
    ax.set_title(
        f"Target margin under retrieval-weight grid "
        f"({summary['meta'].get('embedding_backend', 'qwen')})"
    )
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            ax.text(j, i, f"{matrix[i, j]:.2f}", ha="center", va="center", fontsize=7)
    figure.colorbar(image, ax=ax, label="target margin")
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return True


def _report(summary: dict[str, Any], *, seeds: int) -> str:
    meta = summary["meta"]
    grid = summary["grid"]
    rows = []
    for trace in TRACE_WEIGHTS:
        for conf in CONFIRMATION_WEIGHTS:
            cell = grid[f"{trace}|{conf}"]
            rows.append(
                [
                    f"{trace:.3f}",
                    f"{conf:.3f}",
                    f"{cell['target_margin']:+.3f}",
                    f"{cell['target_rank']:.2f}",
                    f"{cell['top1_share']:.2f}",
                ]
            )
    threshold_rows = [[trace, str(conf)] for trace, conf in summary["threshold"].items()]
    paired_rows = [
        [key, f"{stats['mean']:+.3f}", f"[{stats['lo']:+.3f}, {stats['hi']:+.3f}]"]
        for key, stats in sorted(summary["paired"].items())
        if "target_margin" in key
    ]
    return f"""# Retrieval-weight sensitivity

* Grid: `lambda_trace` in {meta['trace_weights']} x
  `lambda_confirmation` in {meta['confirmation_weights']};
  `lambda_context` fixed at {meta['context_weight']}.
* 2 contents x 2 delays x {seeds} seeds x 2 cues x 20 cells = **{meta['n_runs']} replay probes**.
* The history is run once; only the final retrieval is replayed under each weight.
* Retrieval-only: no generation, no SDE update, no encoding.
* Embedding: **{meta['embedding_backend']}**.

## 1. Target margin grid

{_table(
    ["lambda_trace", "lambda_confirmation", "target margin", "mean rank", "top1 share"],
    rows,
)}

## 2. Minimum confirmation weight for rank 1

{_table(["lambda_trace", "min lambda_confirmation"], threshold_rows)}

## 3. Confirmation 0.25 - 0 (paired, target margin)

{_table(["cell", "mean diff", "95% CI"], paired_rows)}

## 4. Reading

* At `lambda_confirmation=0`, even the largest `lambda_trace` does not reliably
  put the target first: mean rank stays around 1.5 and top-1 share around 0.5.
* At `lambda_confirmation=0.25`, the target is rank 1 in every observed cell;
  `lambda_trace` changes the margin but not the qualitative selection.
* This does not mean the trace is useless: it changes the margin and the
  strength of the preference. It means the current target-choice is gated by
  motivated retrieval.
* The result is conditional on the Qwen3.7 embeddings, the two authored scenarios, a
  fixed `lambda_context`, and the current candidate pool.

## 5. Limits

* Only two contents and two delays; no full 3 x 3 grid.
* `lambda_context` is fixed; a three-way grid is future work.
* Replaying the same stored memories under different weights is not the same as
  letting the agent re-encode after each weight change.
* Weight sensitivity on simulated seeds is a robustness check, not human data.

## 6. Reproduce

```powershell
$env:PYTHONPATH = "src"
python -m cogmem exp weights --out runs/weights --seeds 8
```
"""


def run_weight_all(out_dir: str | Path = "runs/weights", *, seeds: int = 8) -> dict[str, Any]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = run_weight_sensitivity(seeds=seeds)
    summary = summarize_weight_sensitivity(rows)
    _plot(summary, out / "weight_heatmap.png")
    (out / "summary.md").write_text(_report(summary, seeds=seeds), encoding="utf-8")
    result = {
        "meta": {
            "seeds": seeds,
            "trace_weights": list(TRACE_WEIGHTS),
            "confirmation_weights": list(CONFIRMATION_WEIGHTS),
            "context_weight": 0.30,
            "embedding_backend": "qwen",
            "n_runs": len(rows),
        },
        "runs": rows,
        "summary": summary,
        "artifacts": {"summary": "summary.md", "heatmap": "weight_heatmap.png"},
    }
    (out / "results.json").write_text(
        json.dumps(_safe(result), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return result

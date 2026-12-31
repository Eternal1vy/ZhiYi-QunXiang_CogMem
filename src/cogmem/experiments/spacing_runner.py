"""Run and report the spacing-effect study."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Sequence

from .spacing import run_spacing, summarize_spacing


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
    except ImportError:  # pragma: no cover
        return False
    scenarios = summary["meta"]["scenarios"]
    delays = summary["meta"]["delays"]
    figure, axes = plt.subplots(len(scenarios), len(delays), figsize=(9, 5.5), sharey=True)
    modes = [("none", "#8d99ae"), ("massed", "#e76f51"), ("spaced", "#2a9d8f")]
    for row, scenario in enumerate(scenarios):
        for col, delay in enumerate(delays):
            ax = axes[row][col]
            for mode, color in modes:
                cell = summary["cells"].get(f"{scenario}|{delay}|{mode}|full|flashback")
                if cell:
                    ax.bar(mode, cell["target_margin"]["mean"], color=color)
            ax.axhline(0.0, color="#777777", linewidth=0.8, linestyle=":")
            ax.set_title(f"{scenario} / {delay}d", fontsize=9)
            if row == len(scenarios) - 1:
                ax.set_xlabel("schedule")
            if col == 0:
                ax.set_ylabel("target margin")
            ax.grid(axis="y", alpha=0.22)
    figure.suptitle(f"Spacing effect at fixed dose={summary['meta']['dose']}", fontsize=11)
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return True


def _report(summary: dict[str, Any], *, seeds: int) -> str:
    meta = summary["meta"]
    rows = []
    for scenario in meta["scenarios"]:
        for delay in meta["delays"]:
            for mode in ("none", "massed", "spaced"):
                full = summary["cells"].get(f"{scenario}|{delay}|{mode}|full|flashback")
                base = summary["cells"].get(f"{scenario}|{delay}|{mode}|baseline_rag|flashback")
                no_conf = summary["cells"].get(f"{scenario}|{delay}|{mode}|no_confirmation|flashback")
                rows.append(
                    [
                        scenario,
                        str(delay),
                        mode,
                        _cell(full["target_margin"] if full else None),
                        _cell(full["target_strength"] if full else None),
                        _cell(base["target_margin"] if base else None),
                        _cell(no_conf["target_margin"] if no_conf else None),
                    ]
                )
    contrast_rows = [
        [key, f"{stats['mean']:+.3f}", f"[{stats['lo']:+.3f}, {stats['hi']:+.3f}]",
         f"{stats['dz']:+.2f}", f"{stats['p']:.4f}"]
        for key, stats in sorted(summary["contrasts"].items())
    ]
    return f"""# Spacing effect at fixed rehearsal dose

* 2 contents x 2 delays x 3 schedules x 3 conditions x {seeds} seeds x 2 cues
* Total runs: **{meta['n_runs']}**
* Dose fixed at **{meta['dose']}** controlled reactivations for massed/spaced; none = 0.
* Massed: days 2-7; spaced: six points spread over [2, cue_day-4].
* Final cue is retrieval-only; automatic consolidation is disabled.
* Embedding: **{meta['embedding_backend']}**.

## 1. Cell results

{_table(
    ["scenario", "delay", "schedule", "full margin", "full strength", "baseline margin", "no-conf margin"],
    rows,
)}

## 2. Spaced - massed (full model, flashback cue)

Positive `target_strength` means the same number of pulses produce a stronger
trace when distributed. Positive `target_margin` means the same pulse dose
also improves retrieval ranking.

{_table(["cell", "mean diff", "95% CI", "dz", "p"], contrast_rows)}

## 3. Reading

* The spacing manipulation keeps the pulse count constant; it changes only
  timing.  Any difference is therefore a spacing effect, not a dose effect.
* `consolidate()` uses desirable difficulty: a pulse at a weaker trace adds
  more than a pulse at a strong trace.  This predicts spaced > massed.
* `none` is the passive-retention reference; it is not a dose-matched control.
* Retrieval-only means no generation or SDE feedback; this is a memory-probe
  experiment, not a full emotional episode.
* Embeddings use the Qwen3.7 API; DeepSeek is used for LLM API calls only.

## 4. Limits

* Only two delays (30/90) and two contents.
* Massed is "days 2-7", not a single same-day cram; the contrast is
  distributed vs early-clustered.
* The spacing effect is measured through the model's pulse rule, not through
  a human spacing paradigm.

## 5. Reproduce

```powershell
$env:PYTHONPATH = "src"
python -m cogmem exp spacing --out runs/spacing --seeds 10
```
"""


def run_spacing_all(out_dir: str | Path = "runs/spacing", *, seeds: int = 10) -> dict[str, Any]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = run_spacing(seeds=seeds, embedding_backend="qwen")
    summary = summarize_spacing(rows)
    _plot(summary, out / "spacing.png")
    (out / "summary.md").write_text(_report(summary, seeds=seeds), encoding="utf-8")
    result = {
        "meta": {
            "seeds": seeds,
            "templates": ["workplace", "academic"],
            "delays": [30, 90],
            "dose": 6,
            "conditions": ["full", "baseline_rag", "no_confirmation"],
            "embedding_backend": "qwen",
            "n_runs": len(rows),
        },
        "runs": rows,
        "summary": summary,
        "artifacts": {"summary": "summary.md", "plot": "spacing.png"},
    }
    (out / "results.json").write_text(
        json.dumps(_safe(result), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return result

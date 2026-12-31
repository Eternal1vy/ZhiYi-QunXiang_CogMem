"""Run and report the dose-with-affect-feedback study."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Sequence

from .dose_affect import run_dose_affect, summarize_dose_affect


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
    figure, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    colors = {"retrieval": "#8d99ae", "affect": "#264653"}
    for ax, metric, title in zip(
        axes,
        ("target_margin", "delta_v"),
        ("target margin", "cue - control ΔV"),
    ):
        for scenario, linestyle in zip(scenarios, ("-", "--")):
            for mode, color in colors.items():
                values = []
                for delay in delays:
                    cell = summary["cells"].get(
                        f"{scenario}|{delay}|9|{mode}|full|flashback"
                    )
                    values.append(cell[metric]["mean"] if cell else float("nan"))
                ax.plot(
                    delays,
                    values,
                    marker="o",
                    linestyle=linestyle,
                    color=color,
                    label=f"{scenario}/{mode}",
                )
        ax.axhline(0.0, color="#777777", linewidth=0.8, linestyle=":")
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("cue day")
        ax.grid(alpha=0.22)
    axes[0].legend(frameon=False, fontsize=6)
    figure.suptitle("Dose 9: retrieval-only vs affect loop", fontsize=11)
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return True


def _report(summary: dict[str, Any], *, seeds: int) -> str:
    meta = summary["meta"]
    rows = []
    for scenario in meta["scenarios"]:
        for delay in meta["delays"]:
            for dose in meta["doses"]:
                for mode in ("retrieval", "affect"):
                    full = summary["cells"].get(f"{scenario}|{delay}|{dose}|{mode}|full|flashback")
                    rows.append(
                        [
                            scenario,
                            str(delay),
                            str(dose),
                            mode,
                            _cell(full["target_margin"] if full else None),
                            _cell(full["delta_v"] if full else None),
                            _cell(full["recall_valence"] if full else None),
                            _cell(full["temperature"] if full else None),
                        ]
                    )
    effect_rows = [
        [key, f"{stats['mean']:+.3f}", f"[{stats['lo']:+.3f}, {stats['hi']:+.3f}]",
         f"{stats['dz']:+.2f}", f"{stats['p']:.4f}"]
        for key, stats in sorted(summary["effects"].items())
    ]
    return f"""# Dose with affect feedback

* 2 contents x 2 delays x 2 doses x 2 conditions x {seeds} seeds x 2 cues x 2 probe modes
* Total runs: **{meta['n_runs']}**
* `retrieval` = final cue is `agent.recall` only; `affect` = full `chat` (SDE + generation).
* Controlled dose: 0 or 9 reactivations; automatic consolidation disabled.
* Embedding: **{meta['embedding_backend']}** (local BGE).
* `cue - control ΔV` is the emotional flashback proxy; retrieval mode has ΔV=0 by construction.

## 1. Cell results

{_table(
    ["scenario", "delay", "dose", "mode", "target margin", "cue-control ΔV", "recall valence", "temperature"],
    rows,
)}

## 2. Effects

`affect - retrieval` asks whether putting the SDE back changes the probe.
`dose9 - 0 | affect` asks whether rehearsal changes the emotional response
inside the full loop.

{_table(["effect", "mean diff", "95% CI", "dz", "p"], effect_rows)}

## 3. Reading

* If `affect - retrieval` is ~0 for target margin, the retrieval ranking is
  independent of the final emotional loop; if it is large, affect changes which
  memory wins.
* `cue - control ΔV` should be negative for a negative flashback. Its
  magnitude is the behavioural flashback proxy; it is not a human rating.
* Dose 9 vs 0 inside the affect loop tests whether rehearsal changes the
  emotional response, not just memory strength.
* The full mode still uses a deterministic Mock LLM. This isolates the SDE
  feedback from language-model variance.
* Embeddings use the Qwen3.7 API; LLM API calls remain separate.

## 4. Limits

* Only two contents and two delays.
* The emotional response is a model variable, not a physiological measure.
* The mock LLM cannot amplify a retrieved memory through language; a real
  DeepSeek generation run is a separate validation.
* The controlled reactivation is not a natural reminder.

## 5. Reproduce

```powershell
$env:PYTHONPATH = "src"
python -m cogmem exp dose-affect --out runs/dose_affect --seeds 8
```
"""


def run_dose_affect_all(out_dir: str | Path = "runs/dose_affect", *, seeds: int = 8) -> dict[str, Any]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = run_dose_affect(seeds=seeds, embedding_backend="qwen")
    summary = summarize_dose_affect(rows)
    _plot(summary, out / "dose_affect.png")
    (out / "summary.md").write_text(_report(summary, seeds=seeds), encoding="utf-8")
    result = {
        "meta": {
            "seeds": seeds,
            "templates": ["workplace", "academic"],
            "delays": [30, 90],
            "doses": [0, 9],
            "conditions": ["full", "no_confirmation"],
            "embedding_backend": "qwen",
            "n_runs": len(rows),
        },
        "runs": rows,
        "summary": summary,
        "artifacts": {"summary": "summary.md", "plot": "dose_affect.png"},
    }
    (out / "results.json").write_text(
        json.dumps(_safe(result), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return result

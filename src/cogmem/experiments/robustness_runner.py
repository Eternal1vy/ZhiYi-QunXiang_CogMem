"""End-to-end runner for the single-agent robustness study."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Sequence

from ..embeddings import make_embedder
from .robustness import DEFAULT_CONDITIONS, DEFAULT_DELAYS, DEFAULT_TEMPLATES, run_robustness
from .robustness_analysis import summarize_robustness


def _json_safe(value: Any) -> Any:
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return value
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _cell(cell: dict[str, float] | None) -> str:
    if not cell or not cell.get("n"):
        return "-"
    return f"{cell['mean']:.3f} [{cell['lo']:.3f}, {cell['hi']:.3f}]"


def _table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return "\n".join(lines)


def _plot_margin_by_delay(summary: dict[str, Any], path: Path) -> bool:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:  # pragma: no cover
        return False
    scenarios = summary["meta"]["scenarios"]
    delays = summary["meta"]["delays"]
    conditions = [
        ("full", "#264653", "o"),
        ("baseline_rag", "#8d99ae", "s"),
        ("no_confirmation", "#e76f51", "^"),
        ("no_flashback", "#2a9d8f", "D"),
        ("exponential", "#e9c46a", "v"),
    ]
    figure, axes = plt.subplots(1, len(scenarios), figsize=(12, 3.8), sharey=True)
    if len(scenarios) == 1:
        axes = [axes]
    for ax, scenario in zip(axes, scenarios):
        for condition, color, marker in conditions:
            values = []
            for delay in delays:
                cell = summary["cells"].get(f"{scenario}|{delay}|{condition}|flashback")
                values.append(cell["target_margin"]["mean"] if cell else float("nan"))
            ax.plot(delays, values, marker=marker, color=color, label=condition)
        ax.axhline(0.0, color="#777777", linewidth=0.8, linestyle=":")
        ax.set_title(scenario, fontsize=10)
        ax.set_xlabel("cue day")
        ax.grid(alpha=0.22)
    axes[0].set_ylabel("target score margin")
    axes[-1].legend(frameon=False, fontsize=7)
    figure.suptitle("Single-agent robustness: target margin vs delay", fontsize=11)
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return True


def _plot_cue_effect(summary: dict[str, Any], path: Path) -> bool:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:  # pragma: no cover
        return False
    scenarios = summary["meta"]["scenarios"]
    delays = summary["meta"]["delays"]
    figure, axes = plt.subplots(1, len(scenarios), figsize=(12, 3.5), sharey=True)
    if len(scenarios) == 1:
        axes = [axes]
    colors = {"workplace": "#264653", "friendship": "#2a9d8f", "academic": "#e76f51"}
    for ax, scenario in zip(axes, scenarios):
        values = []
        for delay in delays:
            stats = summary["cue_effects"].get(f"{scenario}|{delay}|full|delta_v")
            values.append(stats["mean"] if stats else float("nan"))
        ax.plot(delays, values, marker="o", color=colors.get(scenario, "#264653"))
        ax.axhline(0.0, color="#777777", linewidth=0.8, linestyle=":")
        ax.set_title(scenario, fontsize=10)
        ax.set_xlabel("cue day")
        ax.grid(alpha=0.22)
    axes[0].set_ylabel("cue - control ΔV")
    figure.suptitle("Flashback effect (full model) across content and delay", fontsize=11)
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return True


def _report(summary: dict[str, Any], *, seeds: int) -> str:
    meta = summary["meta"]
    scenarios = meta["scenarios"]
    delays = meta["delays"]
    table_rows = []
    for scenario in scenarios:
        for delay in delays:
            full = summary["cells"].get(f"{scenario}|{delay}|full|flashback")
            base = summary["cells"].get(f"{scenario}|{delay}|baseline_rag|flashback")
            no_conf = summary["cells"].get(f"{scenario}|{delay}|no_confirmation|flashback")
            no_pulse = summary["cells"].get(f"{scenario}|{delay}|no_flashback|flashback")
            expo = summary["cells"].get(f"{scenario}|{delay}|exponential|flashback")
            cue = summary["cue_effects"].get(f"{scenario}|{delay}|full|delta_v")
            table_rows.append(
                [
                    scenario,
                    str(delay),
                    _cell(full["target_margin"] if full else None),
                    _cell(base["target_margin"] if base else None),
                    _cell(no_conf["target_margin"] if no_conf else None),
                    _cell(full["target_strength"] if full else None),
                    _cell(no_pulse["target_strength"] if no_pulse else None),
                    _cell(expo["target_margin"] if expo else None),
                    f"{full['target_selections']['mean']:.1f}" if full else "-",
                    f"{cue['mean']:+.3f} (p={cue['p']:.3f})" if cue else "-",
                ]
            )

    overall_rows = []
    for key, stats in sorted(summary["overall"].items()):
        overall_rows.append(
            [
                key,
                f"{stats['mean']:+.3f}",
                f"[{stats['lo']:+.3f}, {stats['hi']:+.3f}]",
                f"{stats.get('positive_cells', 0):.0f}/{stats.get('n_cells', 0):.0f}",
                f"{stats['dz']:+.2f}",
                f"{stats['p']:.4f}",
                f"{stats.get('p_holm', stats['p']):.4f}",
            ]
        )

    return f"""# CogMem single-agent robustness study

* 3 event contents x 3 cue delays x 5 conditions x {seeds} seeds x 2 cues
* Memory mode: **{meta.get('memory_mode', 'dense')}** (sparse = mundane days advance time but do not retrieve)
* Embedding: **{meta.get('embedding_backend', 'hash')}** ({meta.get('embedding_dim', '?')} dims)
* Total runs: **{meta['n_runs']}**
* Delays: {', '.join(str(d) for d in delays)} days
* Content: {', '.join(scenarios)}
* Primary metric: `target_margin` on the weak cue
* Key comparison: `full` vs `baseline_rag` and `full` vs `no_confirmation`
* Intervals: 95% percentile bootstrap; p-values: paired sign-flip; Holm correction across the ablation family

## 1. Cell-level results

{_table(
    ["scenario", "delay", "full margin", "baseline margin", "no-conf margin", "full strength", "no-flash strength", "exp margin", "full selections", "full cue-control ΔV"],
    table_rows,
)}

## 2. Pooled ablation effects

`predicted cells` counts the 3 x 3 content/delay cells whose mean paired difference is in the predicted direction (positive for margins/strength, negative for cue-control ΔV).

{_table(
    ["comparison", "mean diff", "95% CI", "predicted cells", "dz", "p", "p Holm"],
    overall_rows,
)}

## 3. Reading

* This study is designed to find **boundary conditions**, not to maximize an
  effect. If the full model loses its advantage at 90 days, that is a result:
  it tells us the trace prior is too weak, the retrieval weights are mismatched,
  or the scenario has become semantically ambiguous.
* `full` vs `baseline_rag` tests whether the three-track score adds anything
  beyond cosine. `full` vs `no_confirmation` isolates motivated retrieval.
  `no_flashback` and `exponential` test the two memory-shape assumptions.
* The cue-control ΔV is a within-history manipulation. It should be negative
  for a negative flashback; a positive or null value means the retrieval did
  not carry the target's affect into the state.
* The p-values are on simulated seeds and correlated across content/delay cells.
  Use them as stability diagnostics, not as human-sample inference.

## 4. Known limits

* The histories are still authored by us; changing content is not the same as
  sampling naturalistic experience.
* The same affect annotations are reused across delays, so the study isolates
  retention, not appraisal drift.
* The mock LLM cannot amplify or repair a retrieved memory through language.
* A 90-day simulation has only 12 mundane filler events; it is sparse, not a
  full daily diary.
"""


def run_robustness_all(
    out_dir: str | Path = "runs/robustness",
    *,
    seeds: int = 12,
    silent_fillers: bool = False,
    embedding_backend: str = "hash",
) -> dict[str, Any]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    embedder = make_embedder(backend=embedding_backend)
    rows = run_robustness(
        seeds=seeds,
        cue_days=DEFAULT_DELAYS,
        template_names=DEFAULT_TEMPLATES,
        condition_names=DEFAULT_CONDITIONS,
        profile_names=("neurotic",),
        silent_fillers=silent_fillers,
        embedder=embedder,
    )
    summary = summarize_robustness(rows)
    _plot_margin_by_delay(summary, out / "margin_by_delay.png")
    _plot_cue_effect(summary, out / "cue_effect_by_delay.png")
    report = _report(summary, seeds=seeds)
    (out / "summary.md").write_text(report, encoding="utf-8")
    result = {
        "meta": {
            "seeds": seeds,
            "conditions": list(DEFAULT_CONDITIONS),
            "templates": list(DEFAULT_TEMPLATES),
            "delays": list(DEFAULT_DELAYS),
            "memory_mode": "sparse" if silent_fillers else "dense",
            "embedding_backend": embedding_backend,
            "embedding_dim": int(getattr(embedder, "dim", 0)),
            "n_runs": len(rows),
        },
        "runs": rows,
        "summary": summary,
        "artifacts": {
            "summary": "summary.md",
            "margin_by_delay": "margin_by_delay.png",
            "cue_effect_by_delay": "cue_effect_by_delay.png",
        },
    }
    (out / "results.json").write_text(
        json.dumps(_json_safe(result), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return result

"""End-to-end runner for the explicit rehearsal-dose study."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Sequence

from ..embeddings import make_embedder
from .rehearsal import DEFAULT_CONDITIONS, DEFAULT_DELAYS, DEFAULT_DOSES, DEFAULT_TEMPLATES, run_rehearsal
from .rehearsal_analysis import summarize_rehearsal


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


def _plot_dose_response(summary: dict[str, Any], path: Path) -> bool:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:  # pragma: no cover
        return False
    scenarios = summary["meta"]["scenarios"]
    delays = summary["meta"]["delays"]
    doses = summary["meta"]["doses"]
    conditions = [
        ("full", "#264653", "o"),
        ("baseline_rag", "#8d99ae", "s"),
        ("no_confirmation", "#e76f51", "^"),
        ("exponential", "#e9c46a", "v"),
    ]
    figure, axes = plt.subplots(len(scenarios), len(delays), figsize=(12, 6), sharex=True, sharey=True)
    for row, scenario in enumerate(scenarios):
        for col, delay in enumerate(delays):
            ax = axes[row][col]
            for condition, color, marker in conditions:
                values = []
                for dose in doses:
                    cell = summary["cells"].get(f"{scenario}|{delay}|{dose}|{condition}|flashback")
                    values.append(cell["target_margin"]["mean"] if cell else float("nan"))
                ax.plot(doses, values, marker=marker, color=color, label=condition)
            ax.axhline(0.0, color="#777777", linewidth=0.8, linestyle=":")
            if row == 0:
                ax.set_title(f"{scenario} / {delay}d", fontsize=9)
            if col == 0:
                ax.set_ylabel("target margin")
            if row == len(scenarios) - 1:
                ax.set_xlabel("rehearsal dose")
            ax.grid(alpha=0.22)
    axes[0][-1].legend(frameon=False, fontsize=6)
    figure.suptitle("Controlled rehearsal dose -> retrieval-only target margin", fontsize=11)
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return True


def _plot_strength(summary: dict[str, Any], path: Path) -> bool:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:  # pragma: no cover
        return False
    scenarios = summary["meta"]["scenarios"]
    delays = summary["meta"]["delays"]
    doses = summary["meta"]["doses"]
    figure, axes = plt.subplots(1, len(scenarios), figsize=(11, 3.6), sharey=True)
    if len(scenarios) == 1:
        axes = [axes]
    for ax, scenario in zip(axes, scenarios):
        for delay, color in zip(delays, ("#264653", "#2a9d8f", "#e76f51")):
            values = [
                summary["cells"][f"{scenario}|{delay}|{dose}|full|flashback"]["target_strength"]["mean"]
                for dose in doses
            ]
            ax.plot(doses, values, marker="o", label=f"{delay}d", color=color)
        ax.set_title(scenario, fontsize=10)
        ax.set_xlabel("rehearsal dose")
        ax.grid(alpha=0.22)
    axes[0].set_ylabel("target strength")
    axes[-1].legend(frameon=False, fontsize=7)
    figure.suptitle("Power-law trace plus controlled pulses", fontsize=11)
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return True


def _report(summary: dict[str, Any], *, seeds: int, embedding_backend: str = "hash") -> str:
    meta = summary["meta"]
    table_rows = []
    for scenario in meta["scenarios"]:
        for delay in meta["delays"]:
            for dose in meta["doses"]:
                full = summary["cells"].get(f"{scenario}|{delay}|{dose}|full|flashback")
                base = summary["cells"].get(f"{scenario}|{delay}|{dose}|baseline_rag|flashback")
                no_conf = summary["cells"].get(f"{scenario}|{delay}|{dose}|no_confirmation|flashback")
                expo = summary["cells"].get(f"{scenario}|{delay}|{dose}|exponential|flashback")
                table_rows.append(
                    [
                        scenario,
                        str(delay),
                        str(dose),
                        _cell(full["target_margin"] if full else None),
                        _cell(base["target_margin"] if base else None),
                        _cell(no_conf["target_margin"] if no_conf else None),
                        _cell(expo["target_margin"] if expo else None),
                        _cell(full["target_strength"] if full else None),
                        f"{full['target_pulses']['mean']:.1f}" if full else "-",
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

    dose_rows = []
    for metric, stats in summary["dose_deltas"].items():
        dose_rows.append(
            [
                metric,
                f"{stats['mean']:+.3f}",
                f"[{stats['lo']:+.3f}, {stats['hi']:+.3f}]",
                f"{stats['dz']:+.2f}",
                f"{stats['p']:.4f}",
            ]
        )

    return f"""# CogMem explicit rehearsal-dose study

* 2 contents x 3 delays x 4 doses x 4 conditions x {seeds} seeds x 2 cues
* Total runs: **{meta['n_runs']}**
* Doses: {', '.join(str(d) for d in meta['doses'])} controlled reactivations
* Delays: {', '.join(str(d) for d in meta['delays'])} days
* **Retrieval only**: the final cue does not generate, update the SDE, or encode;
  automatic retrieval practice is disabled. The dose is the only pulse source.
* Primary metric: target margin on the retrieval-only probe.

## 1. Dose x delay x content

{_table(
    ["scenario", "delay", "dose", "full margin", "baseline margin", "no-conf margin", "exp margin", "full strength", "pulses"],
    table_rows,
)}

## 2. Pooled condition effects

`predicted cells` counts template x delay x dose cells whose mean paired difference is positive.

{_table(
    ["comparison", "mean diff", "95% CI", "predicted cells", "dz", "p", "p Holm"],
    overall_rows,
)}

## 3. Dose 9 - dose 0 (full model)

{_table(
    ["metric", "mean diff", "95% CI", "dz", "p"],
    dose_rows,
)}

## 4. Reading

* This experiment removes two confounds from the dense/sparse comparison:
  automatic retrieval practice, and the final generation/SDE feedback.
* If dose changes `target_strength` but not `target_margin`, then pulses are a
  memory-strength manipulation that does not by itself control top-1 retrieval.
* If `full` vs `no_confirmation` is large while dose effects are small, the
  target's rank is primarily motivated retrieval, not trace strength.
* `full` vs `exponential` isolates long-horizon shape while the dose is fixed.
* Retrieval-only means `delta_v` is zero by construction; this study does not
  measure affect.  The earlier dense study covers that loop.

## 5. Limits

* Controlled reactivation is a direct intervention on Track A, not a natural
  reminder; it answers a mechanism question, not an ecological one.
* The final probe has no generation feedback, so it is a lower bound on the
  full agent's memory effect.
* The templates are still authored; embedding backend: **{embedding_backend}**.
"""


def run_rehearsal_all(
    out_dir: str | Path = "runs/rehearsal",
    *,
    seeds: int = 10,
    embedding_backend: str = "hash",
) -> dict[str, Any]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    embedder = make_embedder(backend=embedding_backend)
    rows = run_rehearsal(
        seeds=seeds,
        cue_days=DEFAULT_DELAYS,
        doses=DEFAULT_DOSES,
        template_names=DEFAULT_TEMPLATES,
        condition_names=DEFAULT_CONDITIONS,
        profile_names=("neurotic",),
        embedder=embedder,
    )
    summary = summarize_rehearsal(rows)
    _plot_dose_response(summary, out / "dose_response.png")
    _plot_strength(summary, out / "dose_strength.png")
    (out / "summary.md").write_text(
        _report(summary, seeds=seeds, embedding_backend=embedding_backend),
        encoding="utf-8",
    )
    result = {
        "meta": {
            "seeds": seeds,
            "templates": list(DEFAULT_TEMPLATES),
            "delays": list(DEFAULT_DELAYS),
            "doses": list(DEFAULT_DOSES),
            "conditions": list(DEFAULT_CONDITIONS),
            "retrieval_only": True,
            "embedding_backend": embedding_backend,
            "embedding_dim": int(getattr(embedder, "dim", 0)),
            "n_runs": len(rows),
        },
        "runs": rows,
        "summary": summary,
        "artifacts": {
            "summary": "summary.md",
            "dose_response": "dose_response.png",
            "dose_strength": "dose_strength.png",
        },
    }
    (out / "results.json").write_text(
        json.dumps(_json_safe(result), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return result

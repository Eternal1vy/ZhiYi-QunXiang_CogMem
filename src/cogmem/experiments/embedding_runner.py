"""Run and report the hash-vs-BGE embedding comparison."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Sequence

from .embedding_compare import run_embedding_compare, summarize_embedding_compare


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


def _plot(summary: dict[str, Any], path: Path) -> bool:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:  # pragma: no cover
        return False
    scenarios = summary["meta"]["scenarios"]
    delays = summary["meta"]["delays"]
    figure, axes = plt.subplots(1, len(scenarios), figsize=(10, 3.8), sharey=True)
    if len(scenarios) == 1:
        axes = [axes]
    colors = {"hash": "#8d99ae", "qwen": "#264653", "bge": "#2a9d8f"}
    backends = summary["meta"].get("backends", ["hash", "qwen"])
    for ax, scenario in zip(axes, scenarios):
        for backend in backends:
            values = [
                summary["cells"][f"{backend}|{scenario}|{delay}|full|flashback"]["target_margin"]["mean"]
                for delay in delays
            ]
            ax.plot(delays, values, marker="o", label=backend, color=colors.get(backend, "#264653"))
        ax.axhline(0.0, color="#777777", linewidth=0.8, linestyle=":")
        ax.set_title(scenario, fontsize=10)
        ax.set_xlabel("cue day")
        ax.grid(alpha=0.22)
    axes[0].set_ylabel("full target margin")
    axes[-1].legend(frameon=False)
    figure.suptitle("Hash vs real embedding: full-model target margin", fontsize=11)
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return True


def _report(summary: dict[str, Any], *, seeds: int) -> str:
    meta = summary["meta"]
    real = meta.get("real_backend", "qwen")
    backends = meta.get("backends", ["hash", real])
    rows = []
    for scenario in meta["scenarios"]:
        for delay in meta["delays"]:
            for backend in backends:
                full = summary["cells"].get(f"{backend}|{scenario}|{delay}|full|flashback")
                base = summary["cells"].get(f"{backend}|{scenario}|{delay}|baseline_rag|flashback")
                no_conf = summary["cells"].get(f"{backend}|{scenario}|{delay}|no_confirmation|flashback")
                rows.append(
                    [
                        scenario,
                        str(delay),
                        backend,
                        _cell(full["target_margin"] if full else None),
                        _cell(base["target_margin"] if base else None),
                        _cell(no_conf["target_margin"] if no_conf else None),
                    ]
                )
    contrast_rows = []
    for key, stats in sorted(summary["contrasts"].items()):
        if "full|target_margin" not in key:
            continue
        contrast_rows.append(
            [
                key,
                f"{stats['mean']:+.3f}",
                f"[{stats['lo']:+.3f}, {stats['hi']:+.3f}]",
                f"{stats['dz']:+.2f}",
                f"{stats['p']:.4f}",
            ]
        )
    overall_rows = [
        [metric, f"{stats['mean']:+.3f}", f"[{stats['lo']:+.3f}, {stats['hi']:+.3f}]",
         f"{stats['dz']:+.2f}", f"{stats['p']:.4f}"]
        for metric, stats in summary["overall"].items()
    ]
    gap_rows = [
        [backend, _cell(stats["full_minus_baseline_margin"])]
        for backend, stats in summary["gaps"].items()
    ]
    return f"""# Real embedding comparison: hashing vs {real}

* {len(meta['scenarios'])} contents x {len(meta['delays'])} delays x 3 conditions x {seeds} seeds x 2 cues
* Total runs: **{meta['n_runs']}**
* DeepSeek has no public `/embeddings` endpoint (its models list is chat-only and `/embeddings` returns 404), so this study uses the Qwen3.7 embedding API (`qwen3.7-text-embedding`, 1024 dimensions). All LLM API calls remain separate; the Qwen key is only for embeddings.
* Contrasts are paired `{real} - hash` on the same scenario/delay/seed.

## 1. Full vs baseline vs no-confirmation

{_table(
    ["scenario", "delay", "embedding", "full margin", "baseline margin", "no-conf margin"],
    rows,
)}

## 2. Full-model gap over baseline

{_table(["embedding", "full - baseline margin"], gap_rows)}

## 3. {real} - hash contrasts (full model, flashback cue)

{_table(["cell", "mean diff", "95% CI", "dz", "p"], contrast_rows)}

## 4. Pooled {real} - hash (full model)

{_table(["metric", "mean diff", "95% CI", "dz", "p"], overall_rows)}

## 5. Reading

* If the real embedding lowers the target margin, the hashing result was partly
  a lexical artifact; if it raises it, the semantic competition was previously
  too weak.
* The important robustness check is whether `full > baseline` survives the
  embedding swap, not whether the absolute margin is identical.
* Qwen3.7 is a 1024-dimensional API embedding; DeepSeek is not used for
  embeddings because it has no public endpoint.
* The search space is still small and hand-authored; this is an embedding
  sensitivity check, not a naturalistic benchmark.

## 6. Limits

* Only 2 contents and 2 delays; the full 3 x 3 grid was not rerun with {real}.
* Qwen3.7 is a retrieval embedding model, not a model of autobiographical memory.
* The Qwen embedding API requires `QWEN_API_KEY`; the key is not stored in results.
"""


def run_embedding_compare_all(
    out_dir: str | Path = "runs/embedding_compare",
    *,
    seeds: int = 8,
) -> dict[str, Any]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = run_embedding_compare(seeds=seeds)
    summary = summarize_embedding_compare(rows)
    _plot(summary, out / "embedding_margin.png")
    (out / "summary.md").write_text(_report(summary, seeds=seeds), encoding="utf-8")
    result = {
        "meta": {
            "seeds": seeds,
            "conditions": ["full", "baseline_rag", "no_confirmation"],
            "templates": ["workplace", "academic"],
            "delays": [30, 90],
            "backends": summary["meta"].get("backends", ["hash", "qwen"]),
            "real_backend": summary["meta"].get("real_backend", "qwen"),
            "n_runs": len(rows),
        },
        "runs": rows,
        "summary": summary,
        "artifacts": {"summary": "summary.md", "plot": "embedding_margin.png"},
    }
    (out / "results.json").write_text(
        json.dumps(_json_safe(result), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return result

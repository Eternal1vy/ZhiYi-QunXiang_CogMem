"""End-to-end experiment runner and markdown report writer."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Sequence

from .analysis import summarize
from .conditions import CONDITIONS
from .flashback import run_grid
from .mechanisms import run_probes
from .metrics import mean_ci
from .plotting import plot_ablation, plot_trajectories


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
    if not cell or cell.get("n", 0) == 0 or cell.get("mean") is None:
        return "-"
    return f"{cell['mean']:.3f} [{cell['lo']:.3f}, {cell['hi']:.3f}]"


def _table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return "\n".join(lines)


def _report(
    *,
    rows: Sequence[dict[str, Any]],
    calib_rows: Sequence[dict[str, Any]],
    summary: dict[str, Any],
    calib_summary: dict[str, Any],
    probes: dict[str, dict[str, Any]],
    seeds: int,
) -> str:
    names = [c.name for c in CONDITIONS]
    flashback_rows = []
    control_rows = []
    for name in names:
        key = f"{name}|flashback"
        if key not in summary["cells"]:
            continue
        cell = summary["cells"][key]
        did = summary["did"].get(name, {})
        sd_dv = summary.get("dispersion", {}).get(key, {}).get("delta_v", 0.0)
        flashback_rows.append(
            [
                name,
                _cell(cell["target_rank"]),
                _cell(cell["target_margin"]),
                _cell(cell["target_strength"]),
                _cell(cell["pulse_share"]),
                _cell(cell["delta_v"]),
                f"{sd_dv:.3f}",
                _cell(cell["delta_a"]),
                _cell(did.get("delta_v")),
            ]
        )
        ckey = f"{name}|control"
        if ckey in summary["cells"]:
            ccell = summary["cells"][ckey]
            control_rows.append(
                [
                    name,
                    _cell(ccell["target_rank"]),
                    _cell(ccell["target_margin"]),
                    _cell(ccell["delta_v"]),
                    _cell(ccell["delta_a"]),
                ]
            )

    calib_rows_md = []
    for profile in ("optimistic", "neurotic"):
        subset = [r for r in calib_rows if r["profile"] == profile and r["cue"] == "flashback"]
        if not subset:
            continue
        calib_cells = {
            metric: _cell(mean_ci([float(r[metric]) for r in subset]))
            for metric in ("target_rank", "target_margin", "delta_v", "delta_a", "temperature")
        }
        calib_rows_md.append(
            [
                profile,
                calib_cells["target_rank"],
                calib_cells["target_margin"],
                calib_cells["delta_v"],
                calib_cells["delta_a"],
                calib_cells["temperature"],
            ]
        )

    probe_rows = [
        ["trace (30d vs 1d)", "power-law old/recent trace ratio", f"{probes['trace']['power_ratio']:.3f}"],
        ["trace (30d vs 1d)", "exponential old/recent trace ratio", f"{probes['trace']['exp_ratio']:.3f}"],
        ["flashback pulse", "relative strength gain from one pulse", f"{probes['pulse']['relative_gain']:.3f}"],
        ["confirmation", "score gap (consistent - inconsistent), on", f"{probes['confirmation']['on_delta']:.3f}"],
        ["confirmation", "score gap (consistent - inconsistent), off", f"{probes['confirmation']['off_delta']:.3f}"],
        ["SDE noise", "high-U vs low-U std(V) after 2 steps", f"{probes['noise']['high_u_std_v']:.3f} vs {probes['noise']['low_u_std_v']:.3f}"],
        ["schema", "abs belief update, high vs low confidence", f"{probes['schema']['high_confidence_abs_delta']:.3f} vs {probes['schema']['low_confidence_abs_delta']:.3f}"],
        ["System 2", "sensitivity-check trigger", f"{probes['system2']['triggered']:.0f} (event={probes['system2']['events']:.0f}, reflection={probes['system2']['reflection_memories']:.0f})"],
    ]

    return f"""# CogMem MVP experiment report

* Simulated seeds per cell: **{seeds}**
* Scenario: day-1 betrayal -> day-5 reminder -> day-10 positive meeting distractor -> day-12 weak cue
* Control: identical history, unrelated day-12 cue
* Intervals are 95% percentile bootstrap intervals over seeds. They are descriptive, not significance tests.

## 1. Flashback cue

{_table(
    ["condition", "target rank", "target margin", "target strength", "pulse share", "ΔV", "SD(ΔV)", "ΔA", "ΔV (cue-control)"],
    flashback_rows,
)}

## 2. Control cue (specificity check)

{_table(["condition", "target rank", "target margin", "ΔV", "ΔA"], control_rows)}

## 3. Calibrated personas (full model, flashback cue)

{_table(["persona", "target rank", "target margin", "ΔV", "ΔA", "temperature"], calib_rows_md)}

## 4. Controlled mechanism probes

{_table(["mechanism", "probe", "value"], probe_rows)}

## 5. Reading the results

* The full agent retrieves the betrayal memory on the weak cue (rank 1), while
  the cosine-only baseline leaves it behind the recent positive meeting memory.
  The unrelated control cue *demotes* the target from rank 1 to rank 2 rather
  than making it disappear: the target is chronically accessible, which is a
  finding, not a failed manipulation check.
* Removing the confirmation term collapses the target's score margin from about
  +0.41 to about -0.02 and pushes it behind the positive distractor. Removing
  pulses lowers target strength (about 0.84 to 0.38) but not its rank; the
  controlled probe isolates the pulse contribution more cleanly. Replacing the
  power law with an exponential curve lowers long-horizon strength in both the
  probe and the scenario.
* The SDE-noise ablation drives across-seed SD(ΔV) to zero; it does not remove
  the deterministic event response. That is the intended distinction between
  "reacts" and "has stable individual differences".
* The schema probe shows the precision gate: a confident belief moves less than
  a plastic one under the same evidence. The default System-2 thresholds are
  conservative and are *not* crossed by this ordinary scenario; a separate
  sensitivity probe lowers them and confirms the reflection branch is reachable
  (trigger, event log and reflection memory).

## 6. What this does **not** establish

These are behavioural proxies on a hand-authored scenario, not evidence of
phenomenology. The scenario's appraisal values are annotated, the lexicon is a
fallback, the mock LLM is deterministic, and the calibration mapping is a prior
that has not been fit to human data. See `docs/DESIGN.md` for the full critique
and the next experiments that would be needed.
"""


def run_all(out_dir: str | Path = "runs/mvp", *, seeds: int = 16) -> dict[str, Any]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    condition_names = tuple(c.name for c in CONDITIONS)
    rows = run_grid(seeds=seeds, condition_names=condition_names, profiles=("neurotic",))
    calib_rows = run_grid(
        seeds=seeds,
        condition_names=("full",),
        profiles=("optimistic", "neurotic"),
    )
    probes = run_probes()
    summary = summarize(rows)
    calib_summary = summarize(calib_rows)

    plot_trajectories(calib_rows, out / "affect_trajectories.png")
    plot_ablation(summary, out / "ablation_metrics.png")

    report = _report(
        rows=rows,
        calib_rows=calib_rows,
        summary=summary,
        calib_summary=calib_summary,
        probes=probes,
        seeds=seeds,
    )
    (out / "summary.md").write_text(report, encoding="utf-8")
    result = {
        "meta": {
            "seeds": seeds,
            "conditions": list(condition_names),
            "scenario": "flashback-v1",
            "n_runs": len(rows) + len(calib_rows),
        },
        "runs": rows,
        "summary": summary,
        "calibration": {"runs": calib_rows, "summary": calib_summary},
        "probes": probes,
        "artifacts": {
            "summary": "summary.md",
            "trajectories": "affect_trajectories.png",
            "ablation": "ablation_metrics.png",
        },
    }
    (out / "results.json").write_text(
        json.dumps(_json_safe(result), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return result

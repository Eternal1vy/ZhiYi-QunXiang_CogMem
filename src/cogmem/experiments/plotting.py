"""Optional matplotlib figures for the experiment report."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

import numpy as np


def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def plot_trajectories(rows: Sequence[dict[str, Any]], path: Path) -> bool:
    try:
        plt = _plt()
    except ImportError:  # pragma: no cover - optional dependency
        return False
    profiles = [p for p in ("optimistic", "neurotic") if any(r["profile"] == p for r in rows)]
    if not profiles:
        return False
    figure, axes = plt.subplots(3, 1, figsize=(8.2, 7.0), sharex=True)
    labels = [("valence", "Valence V"), ("arousal", "Arousal A"), ("uncertainty", "Uncertainty U")]
    colors = {"optimistic": "#2a9d8f", "neurotic": "#c44e52"}
    for profile in profiles:
        subset = [
            r for r in rows if r["profile"] == profile and r["cue"] == "flashback"
        ]
        if not subset:
            continue
        length = min(len(item["trajectory"]) for item in subset)
        offsets = [subset[0]["trajectory"][i]["offset"] for i in range(length)]
        for ax, (key, title) in zip(axes, labels):
            values = np.asarray(
                [[r["trajectory"][i][key] for i in range(length)] for r in subset],
                dtype=float,
            )
            mean = values.mean(axis=0)
            std = values.std(axis=0)
            ax.plot(offsets, mean, marker="o", markersize=3, label=profile, color=colors[profile])
            ax.fill_between(offsets, mean - std, mean + std, alpha=0.16, color=colors[profile])
            ax.set_ylabel(title)
            ax.grid(alpha=0.22)
        axes[0].legend(frameon=False, loc="lower left")
    for ax in axes:
        for marker, text in ((1, "betrayal"), (5, "reminder"), (12, "weak cue")):
            ax.axvline(marker, color="#555555", linestyle="--", linewidth=0.8, alpha=0.65)
            if ax is axes[0]:
                ax.text(marker + 0.15, ax.get_ylim()[1] - 0.08, text, fontsize=7, color="#555555")
        ax.set_xlabel("simulated day")
    figure.suptitle("Affect trajectories: same events, different calibrated personas", fontsize=11)
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return True


def plot_ablation(summary: dict[str, Any], path: Path) -> bool:
    try:
        plt = _plt()
    except ImportError:  # pragma: no cover
        return False
    conditions = [c for c in ("full", "no_confirmation", "no_flashback", "exponential", "no_sde_noise", "baseline_rag")]
    available = [
        c for c in conditions if f"{c}|flashback" in summary.get("cells", {})
    ]
    if not available:
        return False
    metrics = [
        ("target_margin", "Target score margin"),
        ("target_strength", "Target trace strength"),
        ("pulse_share", "Pulse share of strength"),
    ]
    figure, axes = plt.subplots(1, 3, figsize=(11.0, 3.6))
    for ax, (metric, title) in zip(axes, metrics):
        values = [
            summary["cells"][f"{c}|flashback"][metric]["mean"]
            for c in available
        ]
        colors = ["#264653" if c == "full" else "#8ab17d" for c in available]
        ax.bar(range(len(available)), values, color=colors)
        ax.set_xticks(range(len(available)))
        ax.set_xticklabels(available, rotation=35, ha="right", fontsize=7)
        ax.set_title(title, fontsize=9)
        ax.grid(axis="y", alpha=0.22)
    figure.suptitle("Ablations on the day-12 flashback cue", fontsize=11)
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)
    return True

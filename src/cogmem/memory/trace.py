"""Track A -- trace memory.

The retention curve is a *phenomenological power law*, not a claim that the
brain solves a fractional differential equation:

    s_j(t) = I_j (1 + (t - t_j) / t0) ** (-gamma_j)
             + sum_k eta_k exp(-(t - tau_k) / tau_k)

The first term gives heavy-tailed forgetting and the second term gives
re-activation / flashback pulses produced by retrieval practice or reflection.
``I_j`` itself is encoded with prediction error and arousal, which is the
peak-end / salience modulation:

    I_j = I0 + g_pe |PE_j| (1 + beta_A A_j) + g_neg max(0, -V_j) ...

All functions are pure: they return updated copies and never mutate a store.
"""

from __future__ import annotations

import math
from datetime import datetime

from ..clock import ensure_aware
from ..config import TraceConfig
from ..types import MemoryItem, MemoryState, TracePulse


def _clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(x)))


def days_between(start: datetime, end: datetime) -> float:
    return max(0.0, (ensure_aware(end) - ensure_aware(start)).total_seconds() / 86_400.0)


def trace_strength(memory: MemoryItem, now: datetime, cfg: TraceConfig) -> float:
    """Current retrievability of one trace, including flashback pulses."""

    age = memory.age_days(now)
    effective_importance = min(1.0, max(0.0, memory.importance + memory.importance_adjustment))
    if cfg.mode == "exponential":
        base = effective_importance * math.exp(-age / cfg.exponential_tau_days)
    else:
        base = effective_importance * (1.0 + age / max(memory.t0_days, 1e-9)) ** (-memory.gamma)

    pulses = 0.0
    for pulse in memory.pulses:
        if pulse.at > ensure_aware(now):
            continue
        pulses += pulse.gain * math.exp(-days_between(pulse.at, now) / max(pulse.tau_days, 1e-9))
    return _clip(base + pulses, 0.0, cfg.max_strength)


def gamma_for(valence: float, arousal: float, cfg: TraceConfig) -> float:
    """Negative, high-arousal traces decay more slowly (lower exponent)."""

    negativity = cfg.gamma_negativity * max(0.0, -valence) * (0.5 + 0.5 * arousal)
    activation = cfg.gamma_arousal * 0.25 * arousal
    return _clip(cfg.gamma_base - negativity - activation, cfg.min_gamma, cfg.max_gamma)


def encode_importance(
    prediction_error: float,
    arousal: float,
    valence: float,
    cfg: TraceConfig,
    *,
    peak_end_index: float | None = None,
) -> float:
    """I_j at encoding, before any later reconsolidation."""

    pe = _clip(abs(prediction_error), 0.0, 1.0)
    arousal = _clip(arousal, 0.0, 1.0)
    importance = cfg.importance_base + cfg.pe_gain * pe * (1.0 + cfg.arousal_beta * arousal)
    importance += cfg.negativity_bonus * max(0.0, -valence) * (0.5 + 0.5 * arousal)
    if peak_end_index is not None:
        # Center the peak-end index around 0.5 so it can add or subtract salience.
        importance += cfg.peak_end_gain * 2.0 * (edge_safe(peak_end_index) - 0.5)
    return round(_clip(importance, 0.02, 1.0), 4)


def edge_safe(x: float) -> float:
    return _clip(x, 0.0, 1.0)


def consolidate(
    memory: MemoryItem,
    now: datetime,
    cfg: TraceConfig,
    *,
    used: bool = True,
    reason: str = "retrieval",
) -> MemoryItem:
    """Retrieval practice: add a decaying pulse, with desirable difficulty."""

    if not used:
        return memory
    now = ensure_aware(now)
    before = trace_strength(memory, now, cfg)
    difficulty = _clip(1.0 - before / max(cfg.max_strength, 1e-9), 0.0, 1.0)
    gain = cfg.pulse_gain + cfg.pulse_difficulty_gain * difficulty
    pulse = TracePulse(at=now, gain=round(gain, 4), tau_days=cfg.pulse_tau_days, reason=reason)
    # Keep I_j immutable after encoding.  Retrieval practice changes
    # retrievability through pulses only; otherwise dose experiments cannot
    # separate "encoded importance" from "reconsolidated importance".
    return memory.model_copy(
        update={
            "pulses": [*memory.pulses, pulse],
            "last_accessed_at": now,
            "rehearsals": memory.rehearsals + 1,
            "state": MemoryState.ACTIVE,
            "low_weight_streak": 0,
        }
    )


def revalue(memory: MemoryItem, now: datetime, cfg: TraceConfig, *, gain: float) -> MemoryItem:
    """System-2 revaluation: an explicit, experiment-visible pulse."""

    now = ensure_aware(now)
    if gain <= 0:
        return memory
    pulse = TracePulse(at=now, gain=round(gain, 4), tau_days=cfg.pulse_tau_days, reason="system2")
    return memory.model_copy(update={"pulses": [*memory.pulses, pulse]})


def maybe_sleep(
    memory: MemoryItem,
    now: datetime,
    cfg: TraceConfig,
    *,
    weight: float | None = None,
) -> MemoryItem:
    """Hysteretic ACTIVE <-> DORMANT transition to avoid state flapping."""

    w = trace_strength(memory, now, cfg) if weight is None else weight
    state = memory.state
    streak = memory.low_weight_streak

    if state == MemoryState.ACTIVE:
        if w < cfg.low_weight:
            streak += 1
            if streak >= cfg.sleep_patience:
                state = MemoryState.DORMANT
                streak = 0
        else:
            streak = 0
    elif state == MemoryState.DORMANT:
        if w >= cfg.high_weight:
            state = MemoryState.ACTIVE
            streak = 0
    return memory.model_copy(update={"state": state, "low_weight_streak": streak})


def compression_candidates(
    memories: list[MemoryItem],
    now: datetime,
    cfg: TraceConfig,
) -> list[MemoryItem]:
    """Old dormant traces eligible for gist compression (a maintenance job)."""

    out: list[MemoryItem] = []
    for m in memories:
        if m.state is MemoryState.DORMANT and m.age_days(now) >= cfg.compress_after_days:
            out.append(m)
    return out

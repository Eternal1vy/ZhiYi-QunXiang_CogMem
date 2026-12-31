"""Controlled probes for the three mechanisms.

These are deliberately small and near-mechanical: they answer "does term X move
the score/state in the predicted direction when everything else is held fixed?"
The flashback scenario answers the separate question "does the coupled loop do
something interesting over time?"
"""

from __future__ import annotations

from datetime import timedelta

import numpy as np

from ..affect import AffectSDE
from ..agent import CognitiveAgent
from ..clock import ManualClock
from ..config import RetrievalConfig, load_config
from ..embeddings import HashingEmbedder
from ..llm import MockLLM
from ..memory.store import SQLiteStore
from ..memory.trace import trace_strength
from ..personas import make_profile
from ..retrieval import retrieve, score_memory
from ..schema import BeliefUpdater
from ..types import Affect, MemoryItem, MemoryKind, TracePulse
from .scenarios import at


def _memory(
    *,
    memory_id: str,
    embedding: list[float],
    now,
    age_days: float,
    importance: float,
    gamma: float,
    stance: dict[str, float] | None = None,
    affect: Affect | None = None,
    scene: str = "周一例会",
) -> MemoryItem:
    created = now - timedelta(days=age_days)
    return MemoryItem(
        id=memory_id,
        agent_id="probe",
        content="周一例会 方案 主管 同事",
        created_at=created,
        last_accessed_at=created,
        importance=importance,
        gamma=gamma,
        t0_days=1.0,
        stance=stance or {},
        affect=affect or Affect(valence=0.0, arousal=0.3, uncertainty=0.3),
        scene=scene,
        embedding=embedding,
    )


def probe_trace(profile_name: str = "neurotic") -> dict[str, float]:
    cfg = load_config()
    profile = make_profile(profile_name)
    embedder = HashingEmbedder(cfg.embed_dim)
    now = at(12)
    embedding = embedder.embed("周一例会 方案").tolist()
    old = _memory(
        memory_id="old",
        embedding=embedding,
        now=now,
        age_days=30.0,
        importance=0.90,
        gamma=0.25,
    )
    recent = _memory(
        memory_id="recent",
        embedding=embedding,
        now=now,
        age_days=1.0,
        importance=0.35,
        gamma=0.35,
    )
    power_cfg = cfg.trace
    exp_cfg = cfg.trace.model_copy(update={"mode": "exponential"})
    power_old = trace_strength(old, now, power_cfg)
    power_recent = trace_strength(recent, now, power_cfg)
    exp_old = trace_strength(old, now, exp_cfg)
    exp_recent = trace_strength(recent, now, exp_cfg)

    retrieval = RetrievalConfig(
        w_relevance=0.0,
        lambda_trace=1.0,
        lambda_context=0.0,
        lambda_confirmation=0.0,
        lambda_unfinished=0.0,
        mmr_lambda=1.0,
    )
    power_scores = [
        score_memory(
            m,
            query_embedding=np.asarray(embedding),
            affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3),
            beliefs={},
            now=now,
            trace_cfg=power_cfg,
            retrieval_cfg=retrieval,
            scene="周一例会",
        ).score
        for m in (old, recent)
    ]
    exp_scores = [
        score_memory(
            m,
            query_embedding=np.asarray(embedding),
            affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3),
            beliefs={},
            now=now,
            trace_cfg=exp_cfg,
            retrieval_cfg=retrieval,
            scene="周一例会",
        ).score
        for m in (old, recent)
    ]
    return {
        "power_old": round(power_old, 6),
        "power_recent": round(power_recent, 6),
        "power_ratio": round(power_old / max(power_recent, 1e-9), 6),
        "exp_old": round(exp_old, 6),
        "exp_recent": round(exp_recent, 6),
        "exp_ratio": round(exp_old / max(exp_recent, 1e-9), 6),
        "power_old_score_advantage": round(power_scores[0] - power_scores[1], 6),
        "exp_old_score_advantage": round(exp_scores[0] - exp_scores[1], 6),
    }


def probe_pulse(profile_name: str = "neurotic") -> dict[str, float]:
    cfg = load_config()
    embedder = HashingEmbedder(cfg.embed_dim)
    now = at(12)
    embedding = embedder.embed("周一例会 方案").tolist()
    base = _memory(
        memory_id="pulse",
        embedding=embedding,
        now=now,
        age_days=8.0,
        importance=0.5,
        gamma=0.30,
    )
    no_pulse = trace_strength(base, now, cfg.trace)
    pulsed = base.model_copy(
        update={"pulses": [TracePulse(at=now - timedelta(days=1), gain=0.40, tau_days=2.5)]}
    )
    with_pulse = trace_strength(pulsed, now, cfg.trace)
    return {
        "no_pulse": round(no_pulse, 6),
        "with_pulse": round(with_pulse, 6),
        "absolute_gain": round(with_pulse - no_pulse, 6),
        "relative_gain": round((with_pulse - no_pulse) / max(no_pulse, 1e-9), 6),
    }


def probe_confirmation(profile_name: str = "neurotic") -> dict[str, float]:
    cfg = load_config()
    profile = make_profile(profile_name)
    embedder = HashingEmbedder(cfg.embed_dim)
    now = at(12)
    embedding = embedder.embed("周一例会 方案").tolist()
    axis = "people_trustworthy"
    belief = float(profile.personality.belief(axis).value)
    direction = 1.0 if belief >= 0 else -1.0
    consistent = _memory(
        memory_id="consistent",
        embedding=embedding,
        now=now,
        age_days=5.0,
        importance=0.5,
        gamma=0.3,
        stance={axis: 0.9 * direction},
    )
    inconsistent = _memory(
        memory_id="inconsistent",
        embedding=embedding,
        now=now,
        age_days=5.0,
        importance=0.5,
        gamma=0.3,
        stance={axis: -0.9 * direction},
    )
    on = profile.retrieval
    off = on.model_copy(update={"lambda_confirmation": 0.0})
    kwargs = dict(
        query_embedding=np.asarray(embedding),
        affect=Affect(valence=0.0, arousal=0.3, uncertainty=0.3),
        beliefs=profile.personality.beliefs,
        now=now,
        trace_cfg=cfg.trace,
        scene="周一例会",
    )
    on_scores = [
        score_memory(m, retrieval_cfg=on, **kwargs).score for m in (consistent, inconsistent)
    ]
    off_scores = [
        score_memory(m, retrieval_cfg=off, **kwargs).score for m in (consistent, inconsistent)
    ]
    return {
        "belief_value": round(belief, 6),
        "on_delta": round(on_scores[0] - on_scores[1], 6),
        "off_delta": round(off_scores[0] - off_scores[1], 6),
        "on_top1": float(
            retrieve(
                [consistent, inconsistent],
                query="周一例会",
                retrieval_cfg=on,
                **kwargs,
            ).ids[0]
            == "consistent"
        ),
        "off_top1": float(
            retrieve(
                [consistent, inconsistent],
                query="周一例会",
                retrieval_cfg=off,
                **kwargs,
            ).ids[0]
            == "consistent"
        ),
    }


def probe_noise(*, n_seeds: int = 120, steps: int = 2, dt: float = 0.2) -> dict[str, float]:
    cfg = load_config().affect
    high_u = Affect(valence=-0.1, arousal=0.45, uncertainty=0.85)
    low_u = Affect(valence=-0.1, arousal=0.45, uncertainty=0.20)
    # Short horizon on purpose: over many days both chains relax to the same
    # stationary band, and the initial-U contrast would be washed out.

    def dispersion(initial: Affect, *, noise: bool) -> tuple[float, float, float]:
        finals: list[list[float]] = []
        for seed in range(n_seeds):
            sde = AffectSDE(cfg, seed=seed, noise=noise)
            z = initial
            for _ in range(steps):
                z = sde.step(z, dt_days=dt)
            finals.append(z.as_vector())
        arr = np.asarray(finals, dtype=float)
        return (
            float(np.std(arr[:, 0])),
            float(np.std(arr[:, 1])),
            float(np.std(arr[:, 2])),
        )

    high = dispersion(high_u, noise=True)
    low = dispersion(low_u, noise=True)
    off = dispersion(high_u, noise=False)
    sde_high = AffectSDE(cfg, seed=0)
    sde_low = AffectSDE(cfg, seed=0)
    return {
        "high_u_std_v": round(high[0], 6),
        "high_u_std_a": round(high[1], 6),
        "high_u_std_u": round(high[2], 6),
        "low_u_std_v": round(low[0], 6),
        "low_u_std_a": round(low[1], 6),
        "low_u_std_u": round(low[2], 6),
        "no_noise_std_v": round(off[0], 6),
        "mean_sigma_high_u": round(float(np.mean(sde_high.noise_scale(high_u))), 6),
        "mean_sigma_low_u": round(float(np.mean(sde_low.noise_scale(low_u))), 6),
    }


def probe_schema(profile_name: str = "balanced") -> dict[str, float | str]:
    cfg = load_config()
    profile = make_profile(profile_name)
    updater = BeliefUpdater(cfg.schema_cfg)
    axis = "people_trustworthy"
    results: dict[str, float | str] = {}
    for label, confidence in (("high_confidence", 0.85), ("low_confidence", 0.20)):
        beliefs = {k: v.model_copy(deep=True) for k, v in profile.personality.beliefs.items()}
        beliefs[axis] = beliefs[axis].model_copy(update={"value": 0.0, "confidence": confidence})
        personality = profile.personality.model_copy(update={"beliefs": beliefs})
        _, outcome = updater.update(
            personality,
            {axis: -0.9},
            uncertainty=0.6,
            graph=None,
        )
        update = outcome.updates[0]
        results[f"{label}_abs_delta"] = round(abs(update.after - update.before), 6)
        results[f"{label}_alpha"] = round(update.alpha, 6)
    return results


def probe_system2(profile_name: str = "neurotic") -> dict[str, float | str]:
    """Sensitivity check for the slow path.

    The default thresholds are deliberately conservative; this probe lowers
    them to verify that the System-2 branch, reflection memory and event log are
    reachable end to end.  It is not evidence that a normal day triggers System 2.
    """

    base = load_config()
    cfg = base.model_copy(
        update={
            "agent": base.agent.model_copy(
                update={
                    "system2_u": 0.20,
                    "system2_a": 0.20,
                    "system2_pe": 0.0,
                    "system2_cooldown_turns": 0,
                }
            )
        }
    )
    profile = make_profile(profile_name)
    store = SQLiteStore(":memory:")
    try:
        agent = CognitiveAgent(
            profile.personality,
            store=store,
            config=cfg,
            llm=MockLLM(),
            clock=ManualClock(),
            affect_cfg=profile.affect,
            retrieval_cfg=profile.retrieval,
            seed=1,
        )
        reply = agent.chat(
            "例会上，我的方案被当众否决，最信任的同事也没有替我说话。",
            scene="例会",
            observed_affect=Affect(valence=-0.9, arousal=0.8, uncertainty=0.8),
        )
        reflections = [
            m for m in store.list_memories(agent.agent_id) if m.kind is MemoryKind.REFLECTION
        ]
        return {
            "triggered": float(reply.system == 2),
            "events": float(len(agent.system2_events)),
            "reflection_memories": float(len(reflections)),
            "affect_after_u": round(reply.affect.uncertainty, 6),
        }
    finally:
        store.close()


def run_probes() -> dict[str, dict[str, float | str]]:
    return {
        "trace": probe_trace(),
        "pulse": probe_pulse(),
        "confirmation": probe_confirmation(),
        "noise": probe_noise(),
        "schema": probe_schema(),
        "system2": probe_system2(),
    }

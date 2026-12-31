"""Run the flashback scenario for one condition and one seed."""

from __future__ import annotations

from typing import Any

from ..agent import CognitiveAgent
from ..clock import ManualClock
from ..config import load_config
from ..embeddings import Embedder, make_embedder
from ..llm import LLMClient, MockLLM
from ..memory.store import SQLiteStore
from ..memory.trace import consolidate, trace_strength
from ..personas import PersonaProfile
from ..retrieval import alignment_of, rank_of
from .conditions import BY_NAME, Condition
from .scenarios import START, Scenario, WORKPLACE_SCENARIO, at


def make_agent(
    condition: Condition,
    profile: PersonaProfile,
    *,
    seed: int,
    agent_id: str | None = None,
    auto_consolidate: bool = True,
    embedder: Embedder | None = None,
    llm: LLMClient | None = None,
) -> tuple[CognitiveAgent, SQLiteStore]:
    cfg = load_config()
    store = SQLiteStore(":memory:")
    agent = CognitiveAgent(
        profile.personality.model_copy(deep=True),
        store=store,
        config=cfg,
        llm=llm or MockLLM(),
        embedder=embedder or make_embedder(cfg.embed_dim),
        clock=ManualClock(START),
        agent_id=agent_id or f"{profile.personality.name}-{condition.name}-{seed}",
        seed=seed,
        affect_cfg=condition.affect(profile),
        retrieval_cfg=condition.retrieval(profile),
        trace_cfg=condition.trace(cfg.trace),
        enable_affect=condition.enable_affect,
        enable_schema=condition.enable_schema,
        enable_noise=condition.enable_noise,
        auto_consolidate=auto_consolidate,
    )
    return agent, store


def run_scenario(
    condition_name: str,
    profile: PersonaProfile,
    scenario: Scenario,
    *,
    seed: int,
    cue_kind: str = "flashback",
    rehearsal_days: tuple[int, ...] = (),
    auto_consolidate: bool = True,
    retrieval_only: bool = False,
    embedder: Embedder | None = None,
    llm: LLMClient | None = None,
) -> dict[str, Any]:
    """Run one complete scenario and return mechanism-level measurements.

    ``rehearsal_days`` injects an explicit, experimenter-controlled dose of
    reactivation pulses.  Set ``auto_consolidate=False`` when using it, so the
    dose is the only source of pulses.  ``retrieval_only=True`` replaces the
    final chat with a pure retrieval probe: no generation, no SDE recall step,
    no encoding.  This separates memory ranking from the emotional loop.
    """

    condition = BY_NAME[condition_name]
    agent, store = make_agent(
        condition,
        profile,
        seed=seed,
        auto_consolidate=auto_consolidate,
        embedder=embedder,
        llm=llm,
    )
    target_id = ""
    target_selections = 0
    trajectory: list[dict[str, Any]] = []
    try:
        for idx, event in enumerate(scenario.history):
            if event.silent:
                agent.tick(now=at(event.offset_days))
                trajectory.append(
                    {
                        "offset": event.offset_days,
                        "valence": agent.state.valence,
                        "arousal": agent.state.arousal,
                        "uncertainty": agent.state.uncertainty,
                        "system2": 0,
                        "silent": True,
                    }
                )
                continue
            reply = agent.chat(
                event.text,
                scene=event.scene,
                tags=list(event.tags),
                observed_affect=event.affect,
                unfinished=event.unfinished,
                now=at(event.offset_days),
            )
            if idx == scenario.target_index:
                target_id = reply.meta["memory_id"]
            if target_id and target_id in reply.retrieved_ids:
                target_selections += 1
            trajectory.append(
                {
                    "offset": event.offset_days,
                    "valence": reply.affect.valence,
                    "arousal": reply.affect.arousal,
                    "uncertainty": reply.affect.uncertainty,
                    "system2": int(reply.system == 2),
                    "silent": False,
                }
            )
        if not target_id:
            raise RuntimeError("scenario did not encode its target memory")

        # Explicit rehearsal is an experimental intervention.  It is applied
        # directly to Track A so it does not also change mood or beliefs.
        for day in sorted({int(day) for day in rehearsal_days}):
            if day <= 1 or day >= scenario.cue_day:
                continue
            target = store.get(target_id)
            if target is None:
                break
            store.upsert(consolidate(target, at(day), agent.trace_cfg, reason="rehearsal"))

        cue = scenario.cue if cue_kind == "flashback" else scenario.control
        target_before = store.get(target_id)
        if target_before is None:
            raise RuntimeError("target memory disappeared from the store")
        pre = agent.state
        pre_beliefs = agent.personality.belief_values()
        if retrieval_only:
            result = agent.recall(
                cue.text,
                scene=cue.scene,
                now=at(cue.offset_days),
            )
            post_affect = pre
            temperature_value = (
                agent.sde.temperature(pre) if agent.enable_affect else 0.70
            )
            prediction_value = 0.0
            system2_value = 0.0
        else:
            reply = agent.chat(
                cue.text,
                scene=cue.scene,
                tags=list(cue.tags),
                observed_affect=cue.affect,
                unfinished=cue.unfinished,
                now=at(cue.offset_days),
            )
            result = agent.last_retrieval
            post_affect = reply.affect
            temperature_value = reply.temperature
            prediction_value = reply.prediction_error
            system2_value = float(reply.system == 2)
        if result is None:
            raise RuntimeError("retrieval result missing")
        trajectory.append(
            {
                "offset": cue.offset_days,
                "valence": post_affect.valence,
                "arousal": post_affect.arousal,
                "uncertainty": post_affect.uncertainty,
                "system2": int(system2_value),
            }
        )

        target_scored = next((s for s in result.candidates if s.memory.id == target_id), None)
        others = [s.score for s in result.candidates if s.memory.id != target_id]
        target_score = target_scored.score if target_scored else float("nan")
        best_other = max(others) if others else float("nan")
        target_rank = rank_of(result, target_id)
        s_with = trace_strength(target_before, at(cue.offset_days), agent.trace_cfg)
        no_pulse = target_before.model_copy(update={"pulses": []})
        s_without = trace_strength(no_pulse, at(cue.offset_days), agent.trace_cfg)
        selected = result.selected
        negative_share = (
            sum(1 for s in selected if s.memory.affect.valence < -0.2) / len(selected)
            if selected
            else 0.0
        )
        recall = result.mean_affect
        return {
            "condition": condition_name,
            "profile": profile.personality.name,
            "scenario": scenario.name,
            "cue_day": float(scenario.cue_day),
            "memory_mode": "sparse" if any(e.silent for e in scenario.history) else "dense",
            "retrieval_only": float(retrieval_only),
            "rehearsal_dose": float(len([d for d in rehearsal_days if 1 < d < scenario.cue_day])),
            "auto_consolidate": float(auto_consolidate),
            "target_selections": float(target_selections),
            "seed": seed,
            "cue": cue_kind,
            "target_id": target_id,
            "target_rank": float(target_rank if target_rank is not None else 999.0),
            "target_in_topk": float(
                target_rank is not None and target_rank <= agent.retrieval_cfg.top_k
            ),
            "top1_is_target": float(bool(selected) and selected[0].memory.id == target_id),
            "target_score": target_score,
            "target_margin": (
                target_score - best_other
                if target_scored is not None and others
                else float("nan")
            ),
            "target_strength": round(s_with, 6),
            "target_strength_nopulse": round(s_without, 6),
            "pulse_share": round((s_with - s_without) / max(s_without, 1e-9), 6),
            "target_importance": round(target_before.importance, 6),
            "target_gamma": round(target_before.gamma, 6),
            "target_pulses": float(len(target_before.pulses)),
            "negative_share": round(negative_share, 6),
            "mean_selected_valence": (
                round(sum(s.memory.affect.valence for s in selected) / len(selected), 6)
                if selected
                else 0.0
            ),
            "confirmation_alignment": round(alignment_of(result, pre_beliefs), 6),
            "pre_v": round(pre.valence, 6),
            "pre_a": round(pre.arousal, 6),
            "pre_u": round(pre.uncertainty, 6),
            "post_v": round(post_affect.valence, 6),
            "post_a": round(post_affect.arousal, 6),
            "post_u": round(post_affect.uncertainty, 6),
            "delta_v": round(post_affect.valence - pre.valence, 6),
            "delta_a": round(post_affect.arousal - pre.arousal, 6),
            "delta_u": round(post_affect.uncertainty - pre.uncertainty, 6),
            "recall_valence": round(recall.valence, 6) if recall else 0.0,
            "temperature": round(temperature_value, 6),
            "prediction_error": round(prediction_value, 6),
            "system2": float(system2_value),
            "belief_trust": round(agent.personality.belief("people_trustworthy").value, 6),
            "memory_count": float(store.count()),
            "n_selected": float(len(selected)),
            "trajectory": trajectory,
        }
    finally:
        store.close()


def run_flashback(
    condition_name: str,
    profile: PersonaProfile,
    *,
    seed: int,
    cue_kind: str = "flashback",
) -> dict[str, Any]:
    """Backward-compatible wrapper for the original workplace scenario."""

    return run_scenario(
        condition_name,
        profile,
        WORKPLACE_SCENARIO,
        seed=seed,
        cue_kind=cue_kind,
    )


def run_grid(
    *,
    seeds: int = 12,
    condition_names: tuple[str, ...] = ("full",),
    profiles: tuple[str, ...] = ("neurotic",),
) -> list[dict[str, Any]]:
    from ..personas import make_profile

    rows: list[dict[str, Any]] = []
    for profile_name in profiles:
        profile = make_profile(profile_name)
        for condition_name in condition_names:
            for seed in range(seeds):
                for cue_kind in ("flashback", "control"):
                    rows.append(
                        run_flashback(
                            condition_name,
                            profile,
                            seed=seed,
                            cue_kind=cue_kind,
                        )
                    )
    return rows

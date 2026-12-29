"""Run the smartwatch Privacy-rumour scenario and compute P1 metrics.

The scenario is intentionally scripted: facts stay fixed, while agents,
network, group norms, trust, media and behaviour evolve.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from cogmem.social import (
    Message,
    SocialConfig,
    SocialKernel,
    intervention_efficacy,
    sdqc_distribution,
    series_from_snapshots,
    smartwatch_groups,
    smartwatch_outlets,
)
from cogmem.social.metrics import half_life, peak, persistence, t50

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = ROOT / "scenarios" / "smartwatch_privacy.json"
OUT = ROOT / "runs" / "social_eval"
ROUNDS = 20
SEEDS = range(5)


def event_messages(
    kernel: SocialKernel,
    event: dict,
    round_no: int,
    story_credibility: float | None = None,
):
    if "outlet_id" in event:
        credibility = event.get("credibility")
        if story_credibility is not None and event["outlet_id"] == "tech_daily":
            credibility = story_credibility
        return [
            "media",
            {
                "outlet_id": event["outlet_id"],
                "content": event["text"],
                "stance": float(event.get("stance", 0.0)),
                "credibility": credibility,
                "kind": event.get("kind", "media"),
                "sdqc": event.get("sdqc"),
            },
        ]
    recipients = (
        tuple(kernel.agents) if event.get("recipients") == "all" else tuple(event.get("recipients", ()))
    )
    return [
        "message",
        Message(
            id=event["id"],
            round=round_no,
            sender=event["sender"],
            recipients=recipients,
            text=event["text"],
            claim_id=event.get("claim_id", kernel.claim_id),
            stance=float(event.get("stance", 0.0)),
            credibility=float(event.get("credibility", 0.5)),
            kind=event.get("kind", "comment"),
            visibility=event.get("visibility", "private"),
            channel=event.get("channel", "public"),
            sdqc=event.get("sdqc"),
        ),
    ]


def run(
    condition: str,
    seed: int,
    *,
    expression_threshold: float = 0.30,
    behavior_threshold: float = 0.45,
    base_public_rate: float = 0.20,
    rounds: int = ROUNDS,
    scale: int = 1,
    collect_snapshots: bool = True,
    initial_belief_shift: float = 0.0,
    media_reach: float | None = None,
    story_credibility: float | None = None,
    within_degree: int | None = None,
    peer_pressure: float | None = None,
    auto_forward: bool = True,
    events_after_round: int | None = None,
    seed_agent: str | None = None,
    seed_group: str | None = None,
    seed_count: int | None = None,
    seed_random_count: int | None = None,
    company_trust: float | None = None,
    media_repetition: int = 1,
    multi_source_rounds: int = 0,
    multi_source_credibility: float | None = None,
    ignition_mode: str | None = None,
    micro_macro_coupling: float = 0.0,
    seed_belief: float | None = None,
    seed_stance: float | None = None,
    confirmation_bias: float = 0.0,
    selective_exposure: float = 0.0,
    group_overrides: dict[str, dict] | None = None,
    interventions: list[dict] | None = None,
    on_round=None,
) -> dict:
    scenario = json.loads(SCENARIO.read_text(encoding="utf-8"))
    groups = []
    for group in smartwatch_groups():
        override = (group_overrides or {}).get(group.group_id, {})
        base_belief = (
            float(override["initial_belief"])
            if "initial_belief" in override
            else group.initial_belief + initial_belief_shift
        )
        changes = {
            "count": int(override["count"]) if "count" in override else group.count * scale,
            "initial_belief": min(1.0, max(0.0, base_belief)),
        }
        if group.group_id == "D":
            changes["behavior_threshold"] = behavior_threshold
        if within_degree is not None:
            changes["within_degree"] = within_degree
        if peer_pressure is not None:
            changes["peer_pressure"] = peer_pressure
        if company_trust is not None:
            changes["trust"] = {**group.trust, "C": company_trust}
        groups.append(replace(group, **changes))
    kernel = SocialKernel(
        groups,
        SocialConfig(
            seed=seed,
            condition=condition,
            auto_forward=auto_forward,
            claim_id=scenario["claim_id"],
            rounds=rounds,
            expression_threshold=expression_threshold,
            base_public_rate=base_public_rate,
            confirmation_bias=confirmation_bias,
            selective_exposure=selective_exposure,
            micro_macro_coupling=micro_macro_coupling,
        ),
        outlets=[
            replace(outlet, reach=media_reach)
            if media_reach is not None and outlet.outlet_id == "tech_daily"
            else outlet
            for outlet in smartwatch_outlets()
        ],
        seed=seed,
    )
    snapshots: list[dict] = []
    if seed_belief is not None:
        if seed_agent is not None:
            if seed_agent not in kernel.agents:
                raise KeyError(f"unknown seed agent {seed_agent!r}")
            kernel.agents[seed_agent].claim().belief = min(1.0, max(0.0, seed_belief))
        if seed_group is not None:
            members = [
                a for a in kernel.agents.values() if a.group_id == seed_group
            ]
            if seed_count is not None:
                members = members[:seed_count]
            for agent in members:
                agent.claim().belief = min(1.0, max(0.0, seed_belief))
        if seed_random_count is not None:
            import random
            rng = random.Random(9000 + seed)
            members = rng.sample(
                list(kernel.agents.values()),
                min(seed_random_count, len(kernel.agents)),
            )
            for agent in members:
                agent.claim().belief = min(1.0, max(0.0, seed_belief))

    # Sandbox interventions: scheduled publishes (round == iv["round"]) and
    # retractions (target stream stops receiving from iv["round"] on).
    schedule = [dict(iv) for iv in (interventions or [])]
    retract_at: dict[str, int] = {}
    for iv in schedule:
        if iv.get("action") == "retract":
            target = str(iv["target"])
            rnd = int(iv["round"])
            retract_at[target] = min(retract_at.get(target, rnd), rnd)

    def stream_active(name: str, round_no: int) -> bool:
        stop = retract_at.get(name)
        return stop is None or round_no < stop

    try:
        for round_no in range(1, rounds + 1):
            kernel.start_round()
            pending, kernel.pending = kernel.pending, []
            queued_public, kernel.public_pending = kernel.public_pending, []
            for message in [*pending, *queued_public]:
                kernel.deliver(message)
            events = []
            if events_after_round is None or round_no <= events_after_round:
                events = sorted(
                    (
                        e
                        for e in scenario["events"]
                        if int(e["round"]) == round_no
                        and condition in e.get("conditions", [])
                    ),
                    key=lambda e: int(e.get("order", 0)),
                )
            for event in events:
                if not stream_active(str(event.get("id", "")), round_no):
                    continue
                if ignition_mode is not None and event.get("id") == "e03_media_story":
                    continue
                if event.get("action") == "takedown":
                    kernel.close_public_channel()
                    continue
                effective = event
                if seed_stance is not None and event.get("id") == "e02_engineer_leak":
                    effective = {**event, "stance": seed_stance}
                kind, payload = event_messages(
                    kernel, effective, round_no, story_credibility=story_credibility
                )
                if kind == "media":
                    kernel.publish(**payload)
                else:
                    kernel.deliver(payload)
                    if event.get("behavior"):
                        kernel.agents[event["sender"]].behavior = event["behavior"]
            if round_no == 1 and ignition_mode is not None:
                if ignition_mode == "credible_media":
                    kernel.publish(
                        "tech_daily",
                        "独立调查：可穿戴设备使用去标识化健康数据训练 AI；公司称无监听、无身份泄露。",
                        stance=0.70,
                        credibility=0.90,
                    )
                elif ignition_mode == "lowcred_rumor":
                    kernel.publish(
                        "tech_daily",
                        "网络传言：智能手表把健康数据交给政府；公司尚未回应。",
                        stance=0.80,
                        credibility=0.20,
                    )
                elif ignition_mode == "consent_warning":
                    kernel.deliver(
                        Message(
                            id="external_consent_warning",
                            round=round_no,
                            sender="C-1",
                            recipients=tuple(kernel.agents),
                            text="提示：为训练 AI，将使用健康数据；撤回同意可能删除数据并停止同步。",
                            claim_id=kernel.claim_id,
                            stance=0.65,
                            credibility=0.90,
                            kind="comment",
                            visibility="public",
                            channel="public",
                            sender_influence=0.9,
                            sender_credibility=0.90,
                            sender_role="company",
                            sdqc="Support",
                        )
                    )
            if (
                media_repetition > 1
                and 1 < round_no <= media_repetition
                and stream_active("e03_media_story", round_no)
            ):
                for event in scenario["events"]:
                    if event.get("id") == "e03_media_story":
                        kind, payload = event_messages(
                            kernel, event, round_no, story_credibility=story_credibility
                        )
                        if kind == "media":
                            kernel.publish(**payload)
            if (
                multi_source_rounds > 1
                and 1 < round_no <= multi_source_rounds
                and stream_active("multi_source", round_no)
            ):
                if round_no % 2 == 0:
                    if stream_active("independent_lab", round_no):
                        kernel.publish(
                            "independent_lab",
                            "独立实验室复核：智能手表确有健康数据上传，匿名化并不彻底。",
                            stance=0.8,
                            credibility=0.90 if multi_source_credibility is None else multi_source_credibility,
                            kind="media",
                            sdqc="Support",
                        )
                elif stream_active("e03_media_story", round_no):
                    for event in scenario["events"]:
                        if event.get("id") == "e03_media_story":
                            kind, payload = event_messages(
                                kernel, event, round_no, story_credibility=story_credibility
                            )
                            if kind == "media":
                                kernel.publish(**payload)
            for iv in schedule:
                if iv.get("action") != "publish" or int(iv.get("round", 0)) != round_no:
                    continue
                if not stream_active("iv:" + str(iv["id"]), round_no):
                    continue
                if iv.get("via", "media") == "media":
                    kernel.publish(
                        str(iv["outlet_id"]),
                        str(iv["text"]),
                        stance=float(iv.get("stance", 0.0)),
                        credibility=iv.get("credibility"),
                        kind=str(iv.get("kind", "media")),
                        sdqc=iv.get("sdqc"),
                    )
                else:
                    visibility = str(iv.get("visibility", "public"))
                    recipients = (
                        tuple(kernel.agents)
                        if visibility == "public" or iv.get("recipients") in (None, "all")
                        else tuple(iv["recipients"])
                    )
                    kernel.deliver(
                        Message(
                            id=str(iv["id"]),
                            round=round_no,
                            sender=str(iv["sender"]),
                            recipients=recipients,
                            text=str(iv["text"]),
                            claim_id=kernel.claim_id,
                            stance=float(iv.get("stance", 0.0)),
                            credibility=(
                                float(iv["credibility"]) if iv.get("credibility") is not None else 0.5
                            ),
                            kind=str(iv.get("kind", "comment")),
                            visibility=visibility,
                            channel=str(
                                iv.get(
                                    "channel",
                                    "public" if visibility == "public" else "private",
                                )
                            ),
                            sdqc=iv.get("sdqc"),
                            sender_credibility=(
                                float(iv["credibility"])
                                if iv.get("credibility") is not None
                                else None
                            ),
                        )
                    )
            kernel.apply_group_norms()
            kernel.apply_behavior_policy()
            if kernel.config.auto_forward:
                kernel.pending = kernel._queue_forwards()
            kernel.public_pending = kernel.apply_public_expressions()
            snapshots.append(kernel.snapshot())
            if on_round is not None:
                on_round(round_no, rounds)

        series = series_from_snapshots(snapshots, threshold=0.6)
        t50_04 = t50(series_from_snapshots(snapshots, threshold=0.4))
        t50_05 = t50(series_from_snapshots(snapshots, threshold=0.5))
        t50_06 = t50(series)
        initial = sum(
            g.initial_belief * g.count for g in groups
        ) / sum(g.count for g in groups)
        debunk_round = next(
            (
                int(e["round"])
                for e in scenario["events"]
                if e.get("kind") == "debunk" and condition in e.get("conditions", [])
            ),
            None,
        )
        final = snapshots[-1]
        agents = final["agents"]
        disabled = sum(1 for a in agents if a["behavior"] == "disabled")
        beliefs = sorted(a["belief"] for a in agents)
        p90 = beliefs[min(len(beliefs) - 1, int(0.9 * len(beliefs)))] if beliefs else 0.0
        trust_company = sum(a["trust_in_company"] for a in agents) / len(agents)
        metrics = {
            "condition": condition,
            "seed": seed,
            "agents": len(kernel.agents),
            "rounds": rounds,
            "mean_initial_belief": round(initial, 6),
            "mean_final_belief": series[-1]["mean_belief"],
            "max_final_belief": round(max(beliefs), 6) if beliefs else 0.0,
            "p90_final_belief": round(p90, 6),
            "mean_peak_belief": peak(series),
            "persistence": persistence(series),
            "penetration_final": series[-1]["penetration"],
            "t50": t50(series),
            "t50_04": t50_04,
            "t50_05": t50_05,
            "t50_06": t50_06,
            "debunk_round": debunk_round,
            "half_life": half_life(
                series,
                intervention_round=debunk_round,
                baseline_mean=initial,
            )
            if debunk_round is not None
            else None,
            "disabled_final": disabled,
            "trust_company_final": round(trust_company, 6),
            "public_records": len(final["public_records"]),
            "expressions": len(final["expressions"]),
            "public_expressions": sum(
                1 for e in final["expressions"] if e["visibility"] in ("public", "media", "post")
            ),
            "trace": len(final["trace"]),
        }
        return {
            "metrics": metrics,
            "series": series,
            "expressions": final["expressions"],
            "snapshot": final,
            "snapshots": snapshots if collect_snapshots else [],
        }
    finally:
        kernel.close()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    for condition in ("none", "debunk", "prebunk"):
        for seed in SEEDS:
            results.append(run(condition, seed))

    by_condition = {
        c: [r for r in results if r["metrics"]["condition"] == c]
        for c in ("none", "debunk", "prebunk")
    }
    summary = {}
    for condition, rows in by_condition.items():
        summary[condition] = {
            "n": len(rows),
            "mean_final_belief": round(
                sum(r["metrics"]["mean_final_belief"] for r in rows) / len(rows), 6
            ),
            "mean_peak_belief": round(
                sum(r["metrics"]["mean_peak_belief"] for r in rows) / len(rows), 6
            ),
            "disabled_final": round(
                sum(r["metrics"]["disabled_final"] for r in rows) / len(rows), 2
            ),
            "trust_company_final": round(
                sum(r["metrics"]["trust_company_final"] for r in rows) / len(rows), 6
            ),
            "t50_values": [r["metrics"]["t50"] for r in rows],
            "half_life_values": [r["metrics"]["half_life"] for r in rows],
            "expressions": sum(r["metrics"]["expressions"] for r in rows),
            "public_expressions": round(
                sum(r["metrics"]["public_expressions"] for r in rows) / len(rows), 2
            ),
        }

    mean_final = {
        condition: sum(
            r["metrics"]["mean_final_belief"] for r in rows
        ) / len(rows)
        for condition, rows in by_condition.items()
    }
    summary["efficacy"] = {
        "debunk_vs_none": round(mean_final["debunk"] - mean_final["none"], 6),
        "prebunk_vs_none": round(mean_final["prebunk"] - mean_final["none"], 6),
        "note": "mean final belief difference across seeds; negative means belief reduction",
    }

    # One representative replay for Unity.
    demo = by_condition["debunk"][0]
    demo_snapshot = demo["snapshot"]
    (OUT / "smartwatch_debunk_seed0.json").write_text(
        json.dumps(demo_snapshot, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    (OUT / "smartwatch_debunk_seed0_rounds.json").write_text(
        json.dumps(demo["snapshots"], ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    (OUT / "smartwatch_series.json").write_text(
        json.dumps(
            {
                c: [r["series"] for r in rows] for c, rows in by_condition.items()
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (OUT / "smartwatch_expressions.json").write_text(
        json.dumps(
            {c: [r["expressions"] for r in rows] for c, rows in by_condition.items()},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (OUT / "smartwatch_metrics.json").write_text(
        json.dumps(
            {
                "summary": summary,
                "runs": [r["metrics"] for r in results],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

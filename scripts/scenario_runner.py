"""Generic scenario runner: all story-specific data comes from a scenario pack.

``run(condition, seed, ...)`` drives one engine run of the pack's frozen fact
script:

- population / outlets / behaviour rule / copy from the pack
- repeated-coverage, multi-source and outlet streams from ``pack.streams``
  (gated by editable knobs such as ``media_repetition`` / ``multi_source_rounds``;
  extra knobs go through ``options``)
- ignition presets (``ignition_mode``) and per-event overrides from the pack
- scheduled publish / retract interventions (sandbox)

The smartwatch scenario's six experiment scripts import this runner through
``run_smartwatch_p1.run`` (a plain re-export).
"""

from __future__ import annotations

import random
from dataclasses import replace

from cogmem.social import Message, SocialConfig, SocialKernel, series_from_snapshots
from cogmem.social.metrics import half_life, peak, persistence, t50
from cogmem.social.pack import Pack, StreamDef, load_pack

ROUNDS = 20


def event_messages(
    kernel: SocialKernel,
    event: dict,
    round_no: int,
    credibility: float | None = None,
):
    """Kernel payload for one scripted event (media publish vs. direct delivery)."""
    if "outlet_id" in event:
        return [
            "media",
            {
                "outlet_id": event["outlet_id"],
                "content": event["text"],
                "stance": float(event.get("stance", 0.0)),
                "credibility": event.get("credibility") if credibility is None else credibility,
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


def _fire_publish(kernel: SocialKernel, stream: StreamDef, opts: dict) -> None:
    cred = opts.get(stream.credibility_key) if stream.credibility_key else None
    if cred is None:
        cred = stream.credibility_default
    kernel.publish(
        str(stream.outlet_id),
        str(stream.text),
        stance=float(stream.stance),
        credibility=cred,
        kind=str(stream.kind),
        sdqc=stream.sdqc,
    )


def _fire_repeat(kernel: SocialKernel, pack: Pack, stream: StreamDef, round_no: int, opts: dict) -> None:
    for event in pack.script.get("events", []):
        if event.get("id") == stream.source_event:
            cred = opts.get(stream.credibility_key) if stream.credibility_key else None
            kind, payload = event_messages(kernel, event, round_no, credibility=cred)
            if kind == "media":
                kernel.publish(**payload)
            return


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
    pack: str | Pack | None = None,
    options: dict | None = None,
) -> dict:
    pack = load_pack(pack)
    scenario = pack.script
    # Knob values addressed by the pack's stream / override definitions.
    opts = {
        "media_repetition": media_repetition,
        "story_credibility": story_credibility,
        "multi_source_rounds": multi_source_rounds,
        "multi_source_credibility": multi_source_credibility,
        "seed_stance": seed_stance,
    }
    if options:
        opts.update(options)
    cred_keys = pack.cred_keys()

    groups = []
    for group in pack.groups:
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
        if pack.behavior is not None and group.role == pack.behavior.role:
            changes["behavior_threshold"] = behavior_threshold
        if within_degree is not None:
            changes["within_degree"] = within_degree
        if peer_pressure is not None:
            changes["peer_pressure"] = peer_pressure
        if company_trust is not None and pack.institution_group_id:
            changes["trust"] = {**group.trust, pack.institution_group_id: company_trust}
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
            if media_reach is not None and outlet.kind == "media"
            else outlet
            for outlet in pack.outlets
        ],
        seed=seed,
        behavior=pack.behavior,
        copy=pack.copy,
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

    def fire_member(member: StreamDef, round_no: int) -> None:
        if member.type == "publish":
            _fire_publish(kernel, member, opts)
        elif member.type == "repeat":
            _fire_repeat(kernel, pack, member, round_no, opts)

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
                event_id = str(event.get("id", ""))
                if not stream_active(event_id, round_no):
                    continue
                ov = pack.event_overrides.get(event_id, {})
                if ignition_mode is not None and ov.get("ignition_skips"):
                    continue
                if event.get("action") == "takedown":
                    kernel.close_public_channel()
                    continue
                effective = event
                stance_key = ov.get("stance_key")
                if stance_key and opts.get(stance_key) is not None:
                    effective = {**event, "stance": opts[stance_key]}
                cred_key = cred_keys.get(event_id)
                kind, payload = event_messages(
                    kernel, effective, round_no,
                    credibility=opts.get(cred_key) if cred_key else None,
                )
                if kind == "media":
                    kernel.publish(**payload)
                else:
                    kernel.deliver(payload)
                    if event.get("behavior"):
                        kernel.agents[event["sender"]].behavior = event["behavior"]
            if round_no == 1 and ignition_mode is not None:
                spec = pack.ignition.get(ignition_mode)
                if spec is not None and spec.get("via", "media") == "media":
                    kernel.publish(
                        str(spec["outlet_id"]),
                        str(spec["text"]),
                        stance=float(spec.get("stance", 0.0)),
                        credibility=spec.get("credibility"),
                        kind=str(spec.get("kind", "media")),
                        sdqc=spec.get("sdqc"),
                    )
                elif spec is not None:
                    recipients = (
                        tuple(kernel.agents)
                        if spec.get("recipients", "all") == "all"
                        else tuple(spec["recipients"])
                    )
                    kernel.deliver(
                        Message(
                            id=str(spec.get("id", f"external_{ignition_mode}")),
                            round=round_no,
                            sender=str(spec["sender"]),
                            recipients=recipients,
                            text=str(spec["text"]),
                            claim_id=kernel.claim_id,
                            stance=float(spec.get("stance", 0.0)),
                            credibility=float(spec.get("credibility", 0.5)),
                            kind=str(spec.get("kind", "comment")),
                            visibility=str(spec.get("visibility", "public")),
                            channel=str(spec.get("channel", "public")),
                            sender_influence=float(spec.get("sender_influence", 1.0)),
                            sender_credibility=(
                                float(spec["sender_credibility"])
                                if spec.get("sender_credibility") is not None
                                else None
                            ),
                            sender_role=spec.get("sender_role"),
                            sdqc=spec.get("sdqc"),
                        )
                    )
            for stream in pack.streams:
                if stream.type not in ("repeat", "alternate") or not stream.rounds_key:
                    continue
                k = opts.get(stream.rounds_key)
                if k is None or not (k > 1 and 1 < round_no <= k):
                    continue
                if not stream_active(stream.stream_id, round_no):
                    continue
                if stream.type == "repeat":
                    _fire_repeat(kernel, pack, stream, round_no, opts)
                    continue
                if not stream.members:
                    continue
                member_id = stream.members[round_no % len(stream.members)]
                member = pack.stream(member_id)
                if member is None or not stream_active(member_id, round_no):
                    continue
                fire_member(member, round_no)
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
        # "disabled_final" is the frozen metrics key: count of agents in the pack's triggered state.
        switched = sum(
            1 for a in agents if pack.behavior is not None and a["behavior"] == pack.behavior.triggered
        )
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
            "disabled_final": switched,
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

"""Convert a reviewed corpus record into a runtime `Scenario`."""

from __future__ import annotations

from ..experiments.scenarios import Scenario, ScenarioEvent
from ..types import Affect
from .models import AffectAnnotation, CorpusRecord


def to_scenario(record: CorpusRecord) -> Scenario:
    s = record.scenario
    a = record.annotation

    def affect(annotation: AffectAnnotation) -> Affect:
        return Affect(
            valence=annotation.valence,
            arousal=annotation.arousal,
            uncertainty=annotation.uncertainty,
        )

    history = [
        ScenarioEvent(
            offset_days=s.target.day,
            text=s.target.text,
            scene=s.target.scene,
            affect=affect(a.target),
            tags=tuple(s.target.tags),
        ),
        ScenarioEvent(
            offset_days=s.rehearsal.day,
            text=s.rehearsal.text,
            scene=s.rehearsal.scene,
            affect=affect(a.rehearsal),
            tags=tuple(s.rehearsal.tags),
        ),
        ScenarioEvent(
            offset_days=s.unfinished.day,
            text=s.unfinished.text,
            scene=s.unfinished.scene,
            affect=affect(a.unfinished),
            tags=tuple(s.unfinished.tags),
            unfinished=True,
        ),
        ScenarioEvent(
            offset_days=s.positive.day,
            text=s.positive.text,
            scene=s.positive.scene,
            affect=affect(a.positive),
            tags=tuple(s.positive.tags),
        ),
    ]
    for filler in s.fillers:
        history.append(
            ScenarioEvent(
                offset_days=filler.day,
                text=filler.text,
                scene=filler.scene,
                affect=Affect(valence=0.0, arousal=0.25, uncertainty=0.25),
                tags=tuple(filler.tags),
            )
        )
    history.sort(key=lambda event: event.offset_days)
    return Scenario(
        name=s.id,
        history=tuple(history),
        cue=ScenarioEvent(
            offset_days=s.cue.day,
            text=s.cue.text,
            scene=s.cue.scene,
            # The cue is deliberately mild; its similarity is annotated in
            # `cue.target_similarity`, not inferred from a strong affect.
            affect=Affect(valence=-0.10, arousal=0.40, uncertainty=0.50),
            tags=tuple(s.cue.tags),
        ),
        control=ScenarioEvent(
            offset_days=s.control.day,
            text=s.control.text,
            scene=s.control.scene,
            affect=Affect(valence=0.05, arousal=0.25, uncertainty=0.20),
            tags=tuple(s.control.tags),
        ),
        target_index=0,
    )

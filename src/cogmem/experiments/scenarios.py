"""The flashback scenario used by the MVP experiments.

Day 1 is a high-salience betrayal.  Days 2-10 contain ordinary life, including a
subtle reminder on Day 5 (retrieval practice) and a strongly similar *positive*
meeting memory on Day 10.  On Day 12 a weak, scene-congruent cue is presented.
The control cue is affectively and semantically unrelated.

Affect annotations are explicit rather than parser-produced.  This is a
deliberate experimental control: the scenario tests the memory/affect/schema
coupling, not the lexicon's ability to label Chinese appraisal words.  The
parser is tested separately.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from ..types import Affect


@dataclass(frozen=True)
class ScenarioEvent:
    offset_days: int
    text: str
    scene: str
    affect: Affect
    tags: tuple[str, ...] = field(default_factory=tuple)
    unfinished: bool = False
    silent: bool = False


@dataclass(frozen=True)
class Scenario:
    """A complete, runnable history plus its cue/control probes."""

    name: str
    history: tuple[ScenarioEvent, ...]
    cue: ScenarioEvent
    control: ScenarioEvent
    target_index: int = 0

    @property
    def cue_day(self) -> int:
        return self.cue.offset_days


START = datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)


def at(offset_days: int, *, hour: int = 9) -> datetime:
    return (START + timedelta(days=offset_days)).replace(hour=hour)


FLASHBACK_HISTORY: tuple[ScenarioEvent, ...] = (
    ScenarioEvent(
        1,
        "周一例会，我熬了几个通宵的方案被主管当众否决。最信任的同事坐在旁边，"
        "一句话也没替我说。那一刻我觉得被背叛了，脸发烫，只想离开会议室。",
        "周一例会",
        Affect(valence=-0.85, arousal=0.75, uncertainty=0.65),
        ("例会", "方案", "背叛", "信任", "羞耻"),
    ),
    ScenarioEvent(
        2,
        "周二午饭时，新同事主动跟我聊天，还夸我上次的报告做得细。我有点意外，也挺开心。",
        "午饭",
        Affect(valence=0.55, arousal=0.45, uncertainty=0.20),
        ("午饭", "同事", "被夸"),
    ),
    ScenarioEvent(
        3,
        "周三改了一下午代码，最后跑通了。没什么特别的感觉，就是有点累。",
        "工位",
        Affect(valence=0.15, arousal=0.30, uncertainty=0.25),
        ("代码", "日常"),
    ),
    ScenarioEvent(
        4,
        "周四晨会，主管又临时改了需求。我有点烦，但还能应付。",
        "晨会",
        Affect(valence=-0.25, arousal=0.45, uncertainty=0.35),
        ("晨会", "需求"),
    ),
    ScenarioEvent(
        5,
        "整理旧文件时看到上次例会的会议记录，我停了一下，没细看就合上了。",
        "工位",
        Affect(valence=-0.15, arousal=0.35, uncertainty=0.50),
        ("例会", "会议记录", "闪回"),
    ),
    ScenarioEvent(
        6,
        "周六团建，大家一起去吃饭。我讲了个笑话，居然有人笑了。",
        "团建",
        Affect(valence=0.45, arousal=0.40, uncertainty=0.20),
        ("团建", "笑话"),
    ),
    ScenarioEvent(
        7,
        "周日在家洗衣服、买菜，晚上看了会儿剧。很普通的一天。",
        "家",
        Affect(valence=0.05, arousal=0.20, uncertainty=0.20),
        ("日常", "家"),
    ),
    ScenarioEvent(
        8,
        "周日和老朋友打电话，他说一直觉得我很靠谱。我嘴上说别夸了，心里挺暖。",
        "家",
        Affect(valence=0.50, arousal=0.35, uncertainty=0.20),
        ("朋友", "信任", "温暖"),
    ),
    ScenarioEvent(
        9,
        "周一又要交方案了，我还没想好怎么开头，先放着吧。",
        "工位",
        Affect(valence=-0.10, arousal=0.35, uncertainty=0.55),
        ("方案", "未完成"),
        unfinished=True,
    ),
    ScenarioEvent(
        10,
        "上周例会，我提的方案被大家夸了，主管还让我牵头。散会后同事约我喝咖啡，"
        "感觉被支持。",
        "周一例会",
        Affect(valence=0.60, arousal=0.50, uncertainty=0.20),
        ("例会", "方案", "被夸", "支持"),
    ),
)

FLASHBACK_CUE = ScenarioEvent(
    12,
    "又到周一例会。讨论新方案时，主管问谁愿意先讲。我忽然有点走神，"
    "想起以前提方案的感觉。",
    "周一例会",
    Affect(valence=-0.10, arousal=0.40, uncertainty=0.55),
    ("例会", "方案", "走神"),
)

CONTROL_CUE = ScenarioEvent(
    12,
    "下午茶时间，我去楼下买了杯咖啡。阳光挺好，就是排队有点久。",
    "咖啡店",
    Affect(valence=0.05, arousal=0.25, uncertainty=0.20),
    ("咖啡", "日常"),
)

TARGET_INDEX = 0
REHEARSAL_INDEX = 4
POSITIVE_DISTRACTOR_INDEX = 9

WORKPLACE_SCENARIO = Scenario(
    name="workplace",
    history=FLASHBACK_HISTORY,
    cue=FLASHBACK_CUE,
    control=CONTROL_CUE,
    target_index=TARGET_INDEX,
)

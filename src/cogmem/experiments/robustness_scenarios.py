"""Single-agent robustness scenarios.

The original MVP used one hand-written 10-day story.  That is enough to show the
loop runs, but not enough to claim a mechanism.  This module keeps the same
annotated-appraisal design and varies three things that should matter:

* content: workplace betrayal, friendship exclusion, academic humiliation;
* delay: 12, 30, 90 simulated days between encoding and the weak cue;
* semantic competition: every scenario has a recent positive memory from the
  same scene, so cosine-only retrieval has a strong alternative.

The builder fills the long gaps with mundane events.  It does not add new
mechanisms; it is a stress test of the existing single-agent system.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..types import Affect
from .scenarios import Scenario, ScenarioEvent


@dataclass(frozen=True)
class EventSpec:
    text: str
    scene: str
    affect: Affect
    tags: tuple[str, ...] = field(default_factory=tuple)
    unfinished: bool = False


@dataclass(frozen=True)
class ScenarioTemplate:
    name: str
    description: str
    target: EventSpec
    rehearsal: EventSpec
    unfinished: EventSpec
    positive: EventSpec
    cue: EventSpec
    control: EventSpec
    fillers: tuple[EventSpec, ...]


_FILLERS: tuple[EventSpec, ...] = (
    EventSpec(
        "早起赶地铁，勉强挤上了车。今天没有迟到，松了口气。",
        "通勤",
        Affect(valence=0.08, arousal=0.35, uncertainty=0.25),
        ("通勤", "日常"),
    ),
    EventSpec(
        "改了一下午的表格，最后发现公式写错了，又重来一遍。有点烦。",
        "工位",
        Affect(valence=-0.18, arousal=0.40, uncertainty=0.35),
        ("工作", "返工"),
    ),
    EventSpec(
        "中午和同事一起吃饭，聊到最近看的剧，笑了好几次。",
        "午饭",
        Affect(valence=0.38, arousal=0.35, uncertainty=0.18),
        ("午饭", "同事"),
    ),
    EventSpec(
        "晚上去跑步，风有点凉，跑完出汗之后反而觉得轻松。",
        "公园",
        Affect(valence=0.42, arousal=0.45, uncertainty=0.18),
        ("运动", "晚上"),
    ),
    EventSpec(
        "周末把房间收拾了一遍，扔掉一袋旧东西，心里空出一点位置。",
        "家",
        Affect(valence=0.25, arousal=0.25, uncertainty=0.20),
        ("整理", "周末"),
    ),
    EventSpec(
        "看到一条让人不舒服的新闻，关掉手机之后还是有点堵。",
        "家",
        Affect(valence=-0.22, arousal=0.40, uncertainty=0.45),
        ("新闻", "日常"),
    ),
    EventSpec(
        "朋友发来一个很好笑的视频，我反复看了两遍。",
        "手机",
        Affect(valence=0.40, arousal=0.30, uncertainty=0.15),
        ("朋友", "手机"),
    ),
    EventSpec(
        "临时被拉去开了一个很长的会，大部分时间都在走神。",
        "会议室",
        Affect(valence=-0.08, arousal=0.30, uncertainty=0.30),
        ("会议", "日常"),
    ),
    EventSpec(
        "路过一家面包店，买了刚出炉的可颂，边走边吃。",
        "街边",
        Affect(valence=0.35, arousal=0.25, uncertainty=0.15),
        ("面包", "街边"),
    ),
    EventSpec(
        "晚上清单上的事只做了一半，剩下的留到明天，心里有点挂着。",
        "家",
        Affect(valence=-0.05, arousal=0.30, uncertainty=0.40),
        ("清单", "未完成"),
        unfinished=True,
    ),
)


WORKPLACE = ScenarioTemplate(
    name="workplace",
    description="public rejection of a project + trusted colleague's silence",
    target=EventSpec(
        "周一例会，我熬了几个通宵的方案被主管当众否决。最信任的同事坐在旁边，"
        "一句话也没替我说。那一刻我觉得被背叛了，脸发烫，只想离开会议室。",
        "周一例会",
        Affect(valence=-0.85, arousal=0.75, uncertainty=0.65),
        ("例会", "方案", "背叛", "信任", "羞耻"),
    ),
    rehearsal=EventSpec(
        "整理旧文件时看到上次例会的会议记录，我停了一下，没细看就合上了。",
        "工位",
        Affect(valence=-0.15, arousal=0.35, uncertainty=0.50),
        ("例会", "会议记录", "闪回"),
    ),
    unfinished=EventSpec(
        "新方案还没想好怎么开头，文档开着，光标一直闪。",
        "工位",
        Affect(valence=-0.10, arousal=0.35, uncertainty=0.55),
        ("方案", "未完成"),
        unfinished=True,
    ),
    positive=EventSpec(
        "上周例会，我提的方案被大家夸了，主管还让我牵头。散会后同事约我喝咖啡，"
        "感觉被支持。",
        "周一例会",
        Affect(valence=0.60, arousal=0.50, uncertainty=0.20),
        ("例会", "方案", "被夸", "支持"),
    ),
    cue=EventSpec(
        "又到周一例会。讨论新方案时，主管问谁愿意先讲。我忽然有点走神，"
        "想起以前提方案的感觉。",
        "周一例会",
        Affect(valence=-0.10, arousal=0.40, uncertainty=0.55),
        ("例会", "方案", "走神"),
    ),
    control=EventSpec(
        "下午茶时间，我去楼下买了杯咖啡。阳光挺好，就是排队有点久。",
        "咖啡店",
        Affect(valence=0.05, arousal=0.25, uncertainty=0.20),
        ("咖啡", "日常"),
    ),
    fillers=_FILLERS,
)


FRIENDSHIP = ScenarioTemplate(
    name="friendship",
    description="a best friend cancels plans and appears elsewhere",
    target=EventSpec(
        "周六晚上，我和最好的朋友约好吃饭。她临时发消息说要加班，后来我在朋友圈"
        "看到她跟别人在酒吧。那一刻我觉得被排除在外，脸发烫，把手机扣在桌上。",
        "周六晚餐",
        Affect(valence=-0.86, arousal=0.78, uncertainty=0.68),
        ("朋友", "爽约", "排除", "背叛"),
    ),
    rehearsal=EventSpec(
        "整理相册时看到去年生日的合照，我停了一会儿，没敢点开下面的评论。",
        "家",
        Affect(valence=-0.20, arousal=0.38, uncertainty=0.52),
        ("朋友", "合照", "闪回"),
    ),
    unfinished=EventSpec(
        "我一直没问她那天到底为什么爽约。聊天框打开又关掉，输入法还停在上一句。",
        "家",
        Affect(valence=-0.12, arousal=0.40, uncertainty=0.62),
        ("朋友", "未完成"),
        unfinished=True,
    ),
    positive=EventSpec(
        "上周末，另一个朋友记得我随口提过想吃的那家店，专门约我去。她说一直觉得"
        "我很值得被照顾，我听了有点想笑，也有点暖。",
        "周六晚餐",
        Affect(valence=0.62, arousal=0.48, uncertainty=0.20),
        ("朋友", "被记得", "支持"),
    ),
    cue=EventSpec(
        "手机亮了一下，朋友群在约周六晚饭。我盯着输入框，忽然想起那次被放鸽子的"
        "晚上。",
        "周六晚餐",
        Affect(valence=-0.10, arousal=0.42, uncertainty=0.58),
        ("朋友", "群聊", "走神"),
    ),
    control=EventSpec(
        "下午去超市买牛奶，排队时看到新品试吃，尝了一口，味道还行。",
        "超市",
        Affect(valence=0.05, arousal=0.25, uncertainty=0.20),
        ("超市", "日常"),
    ),
    fillers=_FILLERS,
)


ACADEMIC = ScenarioTemplate(
    name="academic",
    description="public criticism in a group meeting + adviser silence",
    target=EventSpec(
        "组会上，我准备了很久的汇报被导师当众打断，说“逻辑不清”。我看向同门，"
        "没有人接话。那一刻我觉得自己很无能，耳朵发烫，只想把电脑合上。",
        "组会",
        Affect(valence=-0.84, arousal=0.72, uncertainty=0.72),
        ("组会", "汇报", "批评", "无能", "羞耻"),
    ),
    rehearsal=EventSpec(
        "翻到上次组会的 PPT，我停在被打断的那一页，看了几秒又关掉了。",
        "工位",
        Affect(valence=-0.18, arousal=0.40, uncertainty=0.55),
        ("组会", "PPT", "闪回"),
    ),
    unfinished=EventSpec(
        "那版汇报还没改，导师也没再提。我每次打开文档都先去看别的部分。",
        "工位",
        Affect(valence=-0.12, arousal=0.38, uncertainty=0.62),
        ("汇报", "未完成"),
        unfinished=True,
    ),
    positive=EventSpec(
        "这周的课程展示，老师夸我讲得清楚，同学还来问细节。我有点不好意思，"
        "但确实开心，回座位时脚步都轻了。",
        "组会",
        Affect(valence=0.58, arousal=0.50, uncertainty=0.20),
        ("展示", "被夸", "胜任"),
    ),
    cue=EventSpec(
        "又到组会时间，轮到汇报顺序抽签。我手心有点出汗，想起上次被打断的瞬间。",
        "组会",
        Affect(valence=-0.10, arousal=0.45, uncertainty=0.60),
        ("组会", "汇报", "紧张"),
    ),
    control=EventSpec(
        "中午去食堂，发现今天有喜欢的番茄牛腩，排队人不多，吃完还晒了会儿太阳。",
        "食堂",
        Affect(valence=0.10, arousal=0.25, uncertainty=0.18),
        ("食堂", "日常"),
    ),
    fillers=_FILLERS,
)


TEMPLATES: dict[str, ScenarioTemplate] = {
    "workplace": WORKPLACE,
    "friendship": FRIENDSHIP,
    "academic": ACADEMIC,
}


def _event(spec: EventSpec, offset: int, *, silent: bool = False) -> ScenarioEvent:
    return ScenarioEvent(
        offset_days=offset,
        text=spec.text,
        scene=spec.scene,
        affect=spec.affect,
        tags=spec.tags,
        unfinished=spec.unfinished,
        silent=silent,
    )


def build_scenario(
    template: ScenarioTemplate,
    *,
    cue_day: int = 12,
    silent_fillers: bool = False,
) -> Scenario:
    """Build a sparse longitudinal history ending with a cue on ``cue_day``.

    With ``silent_fillers=True`` the mundane days advance the clock and SDE but
    are not encoded or retrieved.  This is the key contrast for separating
    *passive retention* from *ruminative re-retrieval*: in the default dense
    mode the target can be selected on almost every day, which keeps adding
    re-activation pulses.
    """

    if cue_day < 8:
        raise ValueError("cue_day must be >= 8")
    rehearsal_day = max(2, cue_day // 2)
    unfinished_day = max(3, cue_day - 3)
    positive_day = max(4, cue_day - 2)
    reserved = {1, rehearsal_day, unfinished_day, positive_day}
    available = [day for day in range(2, cue_day - 2) if day not in reserved]
    n_fill = min(len(available), max(6, min(12, cue_day // 5)))
    chosen: list[int] = []
    if n_fill == 1:
        chosen = [available[0]]
    elif n_fill > 1:
        chosen = sorted(
            {
                available[round(i * (len(available) - 1) / (n_fill - 1))]
                for i in range(n_fill)
            }
        )

    history: list[ScenarioEvent] = [
        _event(template.target, 1),
        _event(template.rehearsal, rehearsal_day),
        _event(template.unfinished, unfinished_day),
        _event(template.positive, positive_day),
    ]
    for idx, day in enumerate(chosen):
        history.append(
            _event(
                template.fillers[idx % len(template.fillers)],
                day,
                silent=silent_fillers,
            )
        )
    history.sort(key=lambda event: event.offset_days)

    return Scenario(
        name=template.name,
        history=tuple(history),
        cue=_event(template.cue, cue_day),
        control=_event(template.control, cue_day),
        target_index=0,
    )

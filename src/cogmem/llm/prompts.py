"""Prompt builders.

Prompts are part of the *proposal* layer.  They never carry the authoritative
numeric state back into the system: the reply is generated from the state, and
any JSON extraction is re-validated and clipped by deterministic code.
"""

from __future__ import annotations

from ..types import AXIS_LABELS, Affect, EpisodeCard, EpisodeTurn, MemoryItem, Personality


def _memory_lines(memories: list[MemoryItem], scores: list[float] | None = None) -> str:
    lines: list[str] = []
    for idx, memory in enumerate(memories, start=1):
        score = f"{scores[idx - 1]:+.3f}" if scores and idx - 1 < len(scores) else "n/a"
        lines.append(
            f"[记忆 {idx}] score={score} 场景={memory.scene or '未标注'} "
            f"情绪={memory.affect.label} 内容={memory.content}"
        )
    return "\n".join(lines) if lines else "（这次没有检索到相关记忆）"


def generation_messages(
    *,
    personality: Personality,
    affect: Affect,
    beliefs: dict[str, float],
    user_text: str,
    memories: list[MemoryItem],
    memory_scores: list[float] | None = None,
    scene: str = "",
) -> tuple[str, str]:
    belief_lines = "\n".join(
        f"- {AXIS_LABELS.get(axis, axis)}: {value:+.2f}"
        for axis, value in sorted(beliefs.items(), key=lambda kv: -abs(kv[1]))[:3]
    )
    system = (
        f"你是「{personality.name}」。{personality.description}\n"
        f"表达风格：{personality.style}\n"
        "你不是全知助手：你只有自己的记忆和当前感受。"
        "不要编造未出现在记忆里的具体事实；不要解释心理学机制；只回应对方。"
    )
    user = (
        f"当前内在状态：效价={affect.valence:+.2f}，唤醒={affect.arousal:.2f}，"
        f"不确定={affect.uncertainty:.2f}（{affect.label}）。\n"
        f"当前较确信的看法：\n{belief_lines or '- 还没有稳定看法'}\n"
        f"当前场景：{scene or '未标注'}\n"
        f"浮现出来的记忆：\n{_memory_lines(memories, memory_scores)}\n\n"
        f"对方刚刚说：{user_text}\n\n"
        "请用第一人称说 2-4 句。可以迟疑、可以带情绪，但不要写成分析报告。"
    )
    return system, user


def reflection_messages(
    *,
    personality: Personality,
    affect: Affect,
    memories: list[MemoryItem],
    trigger: str,
) -> tuple[str, str]:
    system = (
        f"你是「{personality.name}」的反思过程。只输出 JSON，不要输出 markdown。"
        '格式：{"reflection": "...", "evidence": {"axis": 0.0}}。'
        "evidence 的取值在 -1 到 1 之间，表示这次反思对五个信念轴的方向性证据；"
        "不能直接写数值型人格参数。"
    )
    memory_text = "\n".join(f"- {m.content}" for m in memories[:5])
    user = (
        f"触发原因：{trigger}\n当前感受：{affect.label}\n"
        f"相关记忆：\n{memory_text}\n"
        "请写一段 2-3 句的第一人称反思，并给出证据向量。"
    )
    return system, user


def peak_end_messages(
    turns: list[EpisodeTurn],
    personality: Personality,
    base: EpisodeCard,
) -> tuple[str, str]:
    system = (
        "你在为一个角色提取“主观情节卡”。只输出 JSON，不要输出 markdown。"
        '字段：{"title": "...", "felt_sense": "...", "peak_quote": "...", '
        '"peak_why": "...", "end_quote": "...", "end_why": "...", "one_line": "..."}。'
        "不要编造未出现的事实。"
    )
    transcript = "\n".join(f"{t.role}: {t.content}" for t in turns)
    user = (
        f"角色：{personality.name}\n对话：\n{transcript}\n"
        f"启发式草稿：title={base.title}; one_line={base.one_line}\n"
        "请改写为更贴近角色主观体验的版本。"
    )
    return system, user

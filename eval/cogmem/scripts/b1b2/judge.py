"""判分。

两档：
- exact_judge：归一化后包含匹配。**只用于 dry-run 与快速回归**；
- llm_judge：真跑用，靠 `judge_model` 注入（官方脚本/官方 prompt）。

⚠️ 正式结论必须用官方评测脚本或抽检过的 LLM judge（一致率 ≥80%，见测量规程 §2.3）。
"""
from __future__ import annotations

import re

_PUNCT = re.compile(r"[^a-z0-9\s]")


def norm(s: str) -> str:
    s = s.lower().strip()
    s = _PUNCT.sub(" ", s)
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def exact_judge(question: str, gold: str, reply: str) -> dict:
    g, r = norm(gold), norm(reply)
    if not g:
        return {"correct": False, "reason": "no gold answer"}
    if g in r:
        return {"correct": True, "reason": "containment"}
    # 拒答题：gold 形如 "not answerable"
    if "not answerable" in g:
        ok = r.startswith("not answerable") or "not answerable" in r
        return {"correct": ok, "reason": "abstention check"}
    return {"correct": False, "reason": "mismatch"}


def llm_judge(question: str, gold: str, reply: str, judge_model) -> dict:
    """judge_model.answer(prompt) -> {"reply": "yes"|"no"}

    规则（v2，2026-12-09 抽检后收紧）：
    - 正确 = 回答包含金标里的关键事实**或约束**；
    - 若金标描述的是用户偏好/限制（兼容性、时间、要避免什么），
      回答必须体现这些约束；一个"对任何用户都成立"的通用回答 → 判错。
    """
    prompt = (
        "You are grading a QA pair about a specific user's personal chat history.\n\n"
        f"Question: {question}\n"
        f"Reference answer: {gold}\n"
        f"Model answer: {reply}\n\n"
        "Rules:\n"
        "1. Grade CORRECT only if the model answer contains the key facts required by the reference answer.\n"
        "2. If the reference answer states the user's preference or constraint "
        "(compatibility, time of day, something to avoid, a specific product/person), "
        "the model answer MUST reflect it. A generic answer that would fit any user is INCORRECT.\n"
        "3. Extra correct detail is fine; contradicting the reference is not.\n\n"
        "Reply with exactly one word: yes or no."
    )
    out = judge_model.answer(prompt)["reply"].strip().lower()
    return {"correct": out.startswith("y"), "reason": f"llm_judge:{out[:10]}"}

"""把历史与问题组装成 prompt。B1 / B2 只有这一处不同。"""
from __future__ import annotations

from truncate import sessions_text

PROMPT = """You are a helpful assistant. Below is the user's chat history.

### Chat history
{history}

### Question
{question}

Answer the question as concisely as possible, using only information from the chat history.
If the answer is not present in the history, reply exactly: Not answerable.
"""


def build_b1(item: dict, kept_sessions: list[dict]) -> dict:
    """B1：整段历史原样拼上，不检索。"""
    return {
        "prompt": PROMPT.format(history=sessions_text(kept_sessions), question=item["question"]),
        "used_ids": [s["sid"] for s in kept_sessions],
        "retrieval": [],
    }


def build_b2(item: dict, hits: list[dict]) -> dict:
    """B2：检索 top-k 块，按相关度顺序拼上。"""
    hist = "\n\n".join(
        f"[{h['cid']} | {h['date']}]\n{h['text']}" for h in hits
    ) or "(no relevant history found)"
    return {
        "prompt": PROMPT.format(history=hist, question=item["question"]),
        "used_ids": [h["cid"] for h in hits],
        "retrieval": [{"cid": h["cid"], "sid": h["sid"], "rank": h["rank"], "score": h["score"]} for h in hits],
    }


def gold_hit(item: dict, used_sids: list[str]) -> str:
    """判断 gold evidence 有没有进输入。返回 yes / no / unknown。"""
    gold = set(item.get("gold_evidence_ids") or [])
    if not gold:
        return "unknown"
    used = set(used_sids)
    # B2 的 used_ids 是 cid，需按 session 前缀匹配
    hit = any(any(u == g or u.startswith(g + "#") for u in used) for g in gold)
    return "yes" if hit else "no"

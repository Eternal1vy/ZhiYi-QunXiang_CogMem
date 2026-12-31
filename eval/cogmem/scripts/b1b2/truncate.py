"""截断策略：窗口装不下时，按整段 session 丢。

策略（跑前必须定死，见测量规程 §6.2）：
  A keep_recent : 丢掉最早的 session（保留最近）
  B keep_early  : 丢掉最近的 session（保留最早）

不做 C（摘要）：它引入第二个模型变量，v1 先不实现。
"""
from __future__ import annotations

STRATEGIES = ("keep_recent", "keep_early")


def approx_tokens(text: str) -> int:
    """粗估 token：英文约 4 字符 1 token。接了真 tokenizer 后替换本函数。"""
    return max(1, len(text) // 4)


def sessions_text(sessions: list[dict]) -> str:
    parts = []
    for s in sessions:
        head = f"[Session {s['sid']} | {s['date']}]"
        body = "\n".join(f"{t['role']}: {t['content']}" for t in s["turns"])
        parts.append(head + "\n" + body)
    return "\n\n".join(parts)


def truncate(sessions: list[dict], max_tokens: int, strategy: str = "keep_recent"):
    """返回 (kept_sessions, meta)。

    meta 必带：truncated / dropped_tokens / kept_ratio（日志要用）。
    """
    if strategy not in STRATEGIES:
        raise ValueError(f"strategy 必须是 {STRATEGIES}")

    total = approx_tokens(sessions_text(sessions))
    if total <= max_tokens:
        return sessions, {"truncated": False, "dropped_tokens": 0,
                          "kept_ratio": 1.0, "total_tokens": total}

    kept = list(sessions)
    # 逐段丢，直到装得下；按 session 整段丢，不切句子
    while kept and approx_tokens(sessions_text(kept)) > max_tokens:
        kept.pop(0 if strategy == "keep_recent" else -1)

    kept_tokens = approx_tokens(sessions_text(kept)) if kept else 0
    return kept, {
        "truncated": True,
        "dropped_tokens": total - kept_tokens,
        "kept_ratio": round(kept_tokens / total, 3),
        "total_tokens": total,
    }

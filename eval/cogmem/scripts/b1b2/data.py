"""LongMemEval 数据适配（真实格式 v1）。

实测字段（longmemeval_s_cleaned.json，2026-12-09 核对）：
  question_id / question_type / question / question_date / answer
  answer_session_ids : list[str]   ← 正确证据所在的 session id
  haystack_dates     : list[str]
  haystack_session_ids: list[str]  ← 与 haystack_sessions 一一对应
  haystack_sessions  : list[list[{"role","content"}]]

内部结构：
  {qid, qtype, question, answer, sessions:[{sid,date,turns}], gold_evidence_ids}
"""
from __future__ import annotations

import json
from pathlib import Path


def iter_items(path: str | Path, limit: int | None = None):
    """流式读 JSON 数组，避免 264MB 一次性进内存。"""
    decoder = json.JSONDecoder()
    buf = ""
    pos = 0
    started = False
    count = 0

    with open(path, "r", encoding="utf-8") as f:
        while True:
            if not started:
                i = buf.find("[")
                if i == -1:
                    buf += f.read(1 << 20)
                    if not buf:
                        return
                    continue
                buf = buf[i + 1:]
                started = True

            # 找下一个对象的起点
            while pos < len(buf) and buf[pos] in " \r\n\t,":
                pos += 1
            if pos >= len(buf):
                chunk = f.read(1 << 20)
                if not chunk:
                    return
                buf = buf[pos:] + chunk
                pos = 0
                continue
            if buf[pos] == "]":
                return

            try:
                obj, end = decoder.raw_decode(buf, pos)
            except json.JSONDecodeError:
                chunk = f.read(1 << 20)
                if not chunk:
                    return
                buf = buf[pos:] + chunk
                pos = 0
                continue

            yield _normalize(obj)
            count += 1
            if limit and count >= limit:
                return
            buf = buf[end:]
            pos = 0


def _normalize(r: dict) -> dict:
    sids = r.get("haystack_session_ids") or []
    dates = r.get("haystack_dates") or []
    raw_sessions = r.get("haystack_sessions") or []

    sessions = []
    for i, sess in enumerate(raw_sessions):
        turns = [{"role": t.get("role", "user"), "content": t.get("content", "")} for t in sess]
        sessions.append({
            "sid": sids[i] if i < len(sids) else f"s{i}",
            "date": dates[i] if i < len(dates) else "",
            "turns": turns,
        })

    return {
        "qid": str(r.get("question_id", "")),
        "qtype": str(r.get("question_type", "unknown")),
        "question": str(r.get("question", "")),
        "question_date": str(r.get("question_date", "")),
        "answer": str(r.get("answer", "")),
        "sessions": sessions,
        "gold_evidence_ids": [str(x) for x in (r.get("answer_session_ids") or [])],
    }


def load_longmemeval(path: str | Path, limit: int | None = None) -> list[dict]:
    return list(iter_items(path, limit))

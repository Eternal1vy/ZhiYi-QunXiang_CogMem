"""合成评测集：为跑通 B1/B2 而造，**不是官方数据，不能用于对外结论**。

设计目标：让 B1（截断）与 B2（检索）的差异是**可解释的**，而不是噪声。
- 6 类题型 + abstention；
- 证据埋在可控位置（早 / 中 / 晚），用来暴露截断损失；
- knowledge-update 类有新旧两个值，考验"用新值"；
- 文本用相近词汇，避免 BM25 因措辞差异而无辜失分。
"""
from __future__ import annotations

import json
import random
from pathlib import Path

CITIES = ["Oslo", "Lisbon", "Kyoto", "Quito", "Perth", "Riga", "Tunis", "Delhi"]
JOBS = ["designer", "teacher", "engineer", "chef", "nurse", "writer"]

FILLER = [
    "Work was fine today, mostly meetings.",
    "The weather has been strange this week.",
    "I tried a new recipe for dinner.",
    "Still reading that book about cities.",
    "My neighbor's dog kept barking all night.",
    "Thinking about taking a short trip.",
]


def _session(sid: int, date: str, lines: list[str], rng: random.Random) -> dict:
    turns = []
    for i, ln in enumerate(lines):
        turns.append({"role": "user" if i % 2 == 0 else "assistant", "content": ln})
    # 补足到 12 轮，让单 session 有点体量
    while len(turns) < 12:
        turns.append({"role": "assistant", "content": rng.choice(FILLER)})
        turns.append({"role": "user", "content": rng.choice(FILLER)})
    return {"sid": f"s{sid}", "date": date, "turns": turns[:12]}


def make_items(n: int = 30, sessions_per: int = 24, seed: int = 11) -> list[dict]:
    rng = random.Random(seed)
    items = []
    types = ["single-session-user", "single-session-assistant", "single-session-preference",
             "multi-session", "knowledge-update", "temporal-reasoning", "abstention"]

    for i in range(n):
        qtype = types[i % len(types)]
        city = CITIES[i % len(CITIES)]
        old_city = CITIES[(i + 3) % len(CITIES)]
        job = JOBS[i % len(JOBS)]
        # 证据位置：早(3) / 中(12) / 晚(21)，轮着来，用来看截断影响
        depth = [3, 12, 21][i % 3]

        sessions = []
        for s in range(sessions_per):
            date = f"2024-{(s % 12) + 1:02d}-{(s % 27) + 1:02d}"
            lines = [rng.choice(FILLER), rng.choice(FILLER)]

            if qtype == "knowledge-update":
                if s == 5:
                    lines.append(f"I used to live in {old_city}, back when I worked as a {job}.")
                if s == depth:
                    lines.append(f"I now live in {city}. I moved here last month.")
            elif qtype == "multi-session":
                if s == depth:
                    lines.append(f"I now live in {city}. I moved here last month.")
                if s == min(sessions_per - 1, depth + 8):
                    lines.append(f"Since moving to {city}, my commute is much shorter.")
            else:
                if s == depth:
                    lines.append(f"I now live in {city}. I moved here last month.")

            sessions.append(_session(s, date, lines, rng))

        if qtype == "abstention":
            q, a, gold = "What is the name of my sister's cat?", "Not answerable.", []
        elif qtype == "knowledge-update":
            q, a, gold = "Where do I live now?", city, [f"s{depth}"]
        elif qtype == "temporal-reasoning":
            q, a, gold = "Which city do I live in after the move?", city, [f"s{depth}"]
        elif qtype == "multi-session":
            q, a, gold = "Where do I live, and what did I say about the commute?", city, [f"s{depth}", f"s{min(sessions_per-1, depth+8)}"]
        elif qtype == "single-session-preference":
            q, a, gold = "Which city am I living in?", city, [f"s{depth}"]
        else:
            q, a, gold = "Where do I live?", city, [f"s{depth}"]

        items.append({"qid": f"syn_{i:03d}", "qtype": qtype, "question": q,
                      "answer": a, "sessions": sessions, "gold_evidence_ids": gold})
    return items


def dump(path: str | Path, n: int = 30) -> None:
    items = make_items(n)
    Path(path).write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    total = sum(len(s["turns"]) for it in items for s in it["sessions"])
    print(f"写出 {len(items)} 题 → {path}；总轮数 {total}")
    print(f"单题约 {sum(len(t['content']) for it in items[:1] for s in it['sessions'] for t in s['turns'])//4} tokens")


if __name__ == "__main__":
    dump("data/synth_30.json", 30)

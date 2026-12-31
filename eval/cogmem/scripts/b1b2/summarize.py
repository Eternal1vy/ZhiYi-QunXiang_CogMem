import json, collections, statistics, glob
files = [
 ("B1 200k", "outputs/real_b1_200k.jsonl"),
 ("B1 32k",  "outputs/real_b1_32k.jsonl"),
 ("B1 8k",   "outputs/real_b1_8k.jsonl"),
 ("B2 k=1",  "outputs/real_b2_k1.jsonl"),
 ("B2 k=5",  "outputs/real_b2_k5.jsonl"),
 ("B2 k=10", "outputs/real_b2_k10.jsonl"),
]
print(f"{'配置':10}{'证据命中':10}{'均tokens':10}{'节选session数':10}{'截断题数'}")
for name, f in files:
    rows=[json.loads(l) for l in open(f,encoding="utf-8")]
    hit=sum(r["gold_evidence_hit"]=="yes" for r in rows)
    tok=statistics.mean(r["input_tokens"] for r in rows)
    uniq=[len({x.split('#')[0] for x in r["retrieved_ids"]}) for r in rows]
    tr=sum(r["truncated"] for r in rows)
    print(f"{name:10}{hit}/{len(rows):<7}{tok:<10.0f}{statistics.mean(uniq):<10.1f}{tr}")

# 按题型
rows=[json.loads(l) for l in open("outputs/real_b2_k1.jsonl",encoding="utf-8")]
c=collections.Counter(r["qtype"] for r in rows)
print("\nB2 k=1 题型分布:", dict(c))
miss=[r for r in rows if r["gold_evidence_hit"]!="yes"]
print("未命中题:", [(r["qid"], r["qtype"]) for r in miss])

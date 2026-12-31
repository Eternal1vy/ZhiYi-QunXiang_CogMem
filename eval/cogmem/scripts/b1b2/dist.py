import json, statistics
from collections import defaultdict
rows=[json.loads(l) for l in open("outputs/telem_24.jsonl",encoding="utf-8")]
gold=[r["gate_score"] for r in rows if r["is_gold"]]
non =[r["gate_score"] for r in rows if not r["is_gold"]]
print(f"gold 候选 {len(gold)} 条：均值 {statistics.mean(gold):.3f}  中位 {statistics.median(gold):.3f}  最大 {max(gold):.3f}")
print(f"non-gold {len(non)} 条：均值 {statistics.mean(non):.3f}  中位 {statistics.median(non):.3f}  最大 {max(non):.3f}")
print(f"gold 在每题池中的数量分布：", end="")
c=defaultdict(int)
for r in rows:
    if r["is_gold"]: c[r["qid"]]+=1
print(f"{len(c)} 题有 gold，平均 {sum(c.values())/len(c):.1f} 条/题")

# 每题：gold 的最高分 vs non-gold 的最高分
byq=defaultdict(lambda:{"g":[],"n":[]})
for r in rows:
    byq[r["qid"]]["g" if r["is_gold"] else "n"].append(r["gate_score"])
print("\n每题 gold 最高分 vs non-gold 最高分（前 8 题）：")
for q in list(byq)[:8]:
    g=max(byq[q]["g"]) if byq[q]["g"] else 0
    n=max(byq[q]["n"]) if byq[q]["n"] else 0
    print(f"  {q[:12]:14} gold_max={g:.3f}  non_max={n:.3f}  {'OK' if g>n else 'BAD'}")

# 分题型：gold 最高分均值
print("\n分题型 gold_max 均值：")
bt=defaultdict(list)
for r in rows:
    if r["is_gold"]: bt[r["question_type"]].append(r["gate_score"])
for t,v in sorted(bt.items()):
    print(f"  {t:<28} n={len(v):<4} 均值 {statistics.mean(v):.3f} 最大 {max(v):.3f}")

import json
from collections import defaultdict
rows=[json.loads(l) for l in open("outputs/telem_bge.jsonl",encoding="utf-8")]
byq=defaultdict(list); qtype={}
for r in rows:
    byq[r["qid"]].append(r); qtype[r["qid"]]=r["question_type"]

def sweep(qids, k=10):
    best=None
    for i in range(0,101):
        tau=i/100
        gh=fr=0
        for q in qids:
            sel=sorted([r for r in byq[q] if r["gate_score"]>=tau], key=lambda r:-r["gate_score"])[:k]
            gh+= any(r["is_gold"] for r in sel)
            fr+= any(not r["is_gold"] for r in sel)
        n=len(qids); u=gh/n-fr/n
        if best is None or u>best[0]: best=(u,tau,gh/n,fr/n)
    return best

print(f"{'题型':<28}{'题数':<6}{'最优τ':<8}{'gold':<8}{'false'}")
for t in sorted(set(qtype.values())):
    qs=[q for q in byq if qtype[q]==t]
    u,tau,g,f=sweep(qs)
    print(f"{t:<28}{len(qs):<6}{tau:<8.2f}{g:<8.0%}{f:.0%}")
u,tau,g,f=sweep(list(byq)); print(f"{'【全局】':<26}{len(byq):<6}{tau:<8.2f}{g:<8.0%}{f:.0%}")

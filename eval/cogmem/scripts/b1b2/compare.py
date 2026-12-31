import json, math
from collections import defaultdict
def load(p): return {r["qid"]: r for r in (json.loads(l) for l in open(p,encoding="utf-8") if l.strip())}
full = load("outputs/qa_b1_full.jsonl")
trunc = load("outputs/qa_b1_60k_v2.jsonl")
b2 = load("outputs/qa_b2_k10_v2.jsonl")

def wilson(k,n,z=1.96):
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d
    h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return c-h, c+h

for name, rows in [("B1 完整(不截断)", full), ("B1 60k截断", trunc), ("B2 k=10", b2)]:
    k=sum(r["judge_result"]=="CORRECT" for r in rows.values()); n=len(rows)
    lo,hi=wilson(k,n)
    tok=sum(r["input_tokens"] for r in rows.values())/n
    hit=sum(r["gold_evidence_hit"]=="yes" for r in rows.values())
    print(f"{name:18} {k}/{n} = {k/n:.1%}  CI[{lo:.0%},{hi:.0%}]  证据 {hit}/{n}  均{tok:,.0f} tokens")

print("\n分题型（完整B1 vs B2）：")
bt=defaultdict(lambda:[0,0,0])
for q,r in full.items():
    bt[r["qtype"]][1]+=1
    if r["judge_result"]=="CORRECT": bt[r["qtype"]][0]+=1
for q,r in b2.items():
    bt[r["qtype"]][2]+=1 if r["judge_result"]=="CORRECT" else 0
for t,(a,tot,c) in sorted(bt.items()):
    print(f"  {t:<28} B1 {a}/{tot}   B2 {c}/{tot}")

# 配对 McNemar: 完整B1 vs B2
ob=ob2=both=neither=0
for q in full:
    a=full[q]["judge_result"]=="CORRECT"; b=b2[q]["judge_result"]=="CORRECT"
    if a and b: both+=1
    elif b: ob2+=1
    elif a: ob+=1
    else: neither+=1
n=ob+ob2; k=min(ob,ob2)
p=min(1, sum(math.comb(n,i) for i in range(0,k+1))/2**n*2) if n else 1
print(f"\n配对（完整B1 vs B2）：都对 {both} | 只B2对 {ob2} | 只B1对 {ob} | 都错 {neither} | McNemar p={p:.3f}")

# 完整B1 vs 截断B1
ob=ob2=0
for q in full:
    a=full[q]["judge_result"]=="CORRECT"; b=trunc[q]["judge_result"]=="CORRECT"
    if a and not b: ob+=1
    if b and not a: ob2+=1
n=ob+ob2; k=min(ob,ob2)
p=min(1, sum(math.comb(n,i) for i in range(0,k+1))/2**n*2) if n else 1
print(f"配对（完整B1 vs 60k截断B1）：改好 {ob} | 改坏 {ob2} | McNemar p={p:.3f}")

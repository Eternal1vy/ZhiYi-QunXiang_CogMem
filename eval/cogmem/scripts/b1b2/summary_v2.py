import json, statistics
from collections import defaultdict
def load(p): return [json.loads(l) for l in open(p,encoding="utf-8") if l.strip()]
for name,f in [("B2","outputs/qa_b2_k10_v2.jsonl"),("B1","outputs/qa_b1_60k_v2.jsonl")]:
    rows=load(f); n=len(rows)
    ok=sum(r["judge_result"]=="CORRECT" for r in rows)
    hit=[r for r in rows if r["gold_evidence_hit"]=="yes"]
    hc=sum(r["judge_result"]=="CORRECT" for r in hit)
    print(f"\n{name}: {ok}/{n} = {ok/n:.1%} | 证据命中 {len(hit)}/{n} = {len(hit)/n:.0%} | 命中→答对 {hc}/{len(hit)} = {hc/max(1,len(hit)):.1%} | 均 {statistics.mean(r['input_tokens'] for r in rows):.0f} tokens")
    bt=defaultdict(lambda:[0,0])
    for r in rows:
        bt[r["qtype"]][1]+=1
        if r["judge_result"]=="CORRECT": bt[r["qtype"]][0]+=1
    for t,(c,tot) in sorted(bt.items()): print(f"   {t:<28}{c}/{tot}")

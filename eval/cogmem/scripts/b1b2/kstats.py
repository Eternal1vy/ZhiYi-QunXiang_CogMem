import json, math
from collections import defaultdict
def load(p): return [json.loads(l) for l in open(p,encoding="utf-8") if l.strip()]
ks={}
for k in (3,5,8,10):
    rows=load(f"outputs/ksweep/k{k}.jsonl"); ks[k]=rows
print(f"{'k':<4}{'准确率':<9}{'tokens':<9}{'每分钱准确率':<12}{'vs k=10'}")
base=ks[10]
for k in (3,5,8,10):
    rows=ks[k]; n=len(rows)
    acc=sum(r['judge']=='CORRECT' for r in rows)/n
    tok=sum(r['input_tokens'] for r in rows)/n
    if k==10: d="—"
    else:
        imp=deg=0
        for x,y in zip(rows,base):
            a=x['judge']=="CORRECT"; b=y['judge']=="CORRECT"
            if a and not b: imp+=1
            if b and not a: deg+=1
        nn=imp+deg; kk=min(imp,deg)
        p=1.0 if nn==0 else min(1, 2*sum(math.comb(nn,i) for i in range(0,kk+1))/2**nn)
        d=f"+{imp}/-{deg} p={p:.2f}"
    print(f"{k:<4}{acc:<9.1%}{tok:<9.0f}{acc/(tok/1000):<12.3f}{d}")

print("\n分题型（k=10）：")
bt=defaultdict(lambda:[0,0])
for r in base:
    bt[r['qtype']][1]+=1
    if r['judge']=='CORRECT': bt[r['qtype']][0]+=1
for t,(c,tot) in sorted(bt.items()): print(f"  {t:<28}{c}/{tot}")

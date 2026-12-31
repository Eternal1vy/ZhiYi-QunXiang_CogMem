import json, math
def load(p): return [json.loads(l) for l in open(p,encoding="utf-8") if l.strip()]
paths={3:"outputs/ksweep/k3.jsonl",5:"outputs/ksweep/k5.jsonl",8:"outputs/ksweep/k8.jsonl",
       10:"outputs/ksweep/k10.jsonl",15:"outputs/ksweep2/k15.jsonl",20:"outputs/ksweep2/k20.jsonl"}
data={k:load(v) for k,v in paths.items()}
def mc(a,b):
    imp=deg=0
    for x,y in zip(a,b):
        p=x['judge']=="CORRECT"; q=y['judge']=="CORRECT"
        if p and not q: imp+=1
        if q and not p: deg+=1
    n=imp+deg; k=min(imp,deg)
    p=1.0 if n==0 else min(1, 2*sum(math.comb(n,i) for i in range(0,k+1))/2**n)
    return imp,deg,p
print(f"{'k':<4}{'准确率':<9}{'tokens':<9}{'vs k=10':<18}")
for k in sorted(data):
    rows=data[k]; n=len(rows)
    acc=sum(r['judge']=='CORRECT' for r in rows)/n
    tok=sum(r['input_tokens'] for r in rows)/n
    if k==10: d="—"
    else:
        i,dg,p=mc(rows,data[10]); d=f"+{i}/-{dg} p={p:.2f}"
    print(f"{k:<4}{acc:<9.1%}{tok:<9.0f}{d}")
i,dg,p=mc(data[20],data[15])
print(f"\nk=20 vs k=15: +{i}/-{dg} p={p:.2f}")

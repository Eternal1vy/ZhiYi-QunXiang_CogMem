import json, math, statistics
from collections import defaultdict
def load(p): return [json.loads(l) for l in open(p,encoding="utf-8") if l.strip()]
base="outputs/confirm120/"
d={n: load(base+n+".jsonl") for n in ("k5","k10","k15","tau065")}
def wilson(k,n,z=1.96):
    p=k/n; dd=1+z*z/n; c=(p+z*z/(2*n))/dd
    h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/dd
    return c-h,c+h
def mc(a,b):
    imp=deg=0
    for x,y in zip(a,b):
        p=x["judge"]=="CORRECT"; q=y["judge"]=="CORRECT"
        if p and not q: imp+=1
        if q and not p: deg+=1
    n=imp+deg; k=min(imp,deg)
    p=1.0 if n==0 else min(1, 2*sum(math.comb(n,i) for i in range(0,k+1))/2**n)
    return imp,deg,p
print(f"{'配置':<9}{'准确率':<9}{'95%CI':<18}{'k':<7}{'tokens':<9}{'vs k=10'}")
for name in ("k5","k10","k15","tau065"):
    rows=d[name]; n=len(rows)
    c=sum(r["judge"]=="CORRECT" for r in rows)
    lo,hi=wilson(c,n)
    tok=statistics.mean(r["input_tokens"] for r in rows)
    kk=statistics.mean(r["k"] for r in rows)
    if name=="k10": cmp="—"
    else:
        i,dg,p=mc(rows,d["k10"]); cmp=f"+{i}/-{dg} p={p:.4f}"
    print(f"{name:<9}{c/n:<9.1%}[{lo:.0%},{hi:.0%}]{'':6}{kk:<7.1f}{tok:<9.0f}{cmp}")

print("\n分题型（k=10）：")
bt=defaultdict(lambda:[0,0])
for r in d["k10"]:
    bt[r["qtype"]][1]+=1
    if r["judge"]=="CORRECT": bt[r["qtype"]][0]+=1
for t,(c,tot) in sorted(bt.items()): print(f"  {t:<28}{c}/{tot}  {c/tot:.0%}")

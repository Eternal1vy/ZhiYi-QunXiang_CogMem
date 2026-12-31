import json, math, glob
from collections import defaultdict
def load(p): return [json.loads(l) for l in open(p,encoding="utf-8") if l.strip()]

print("=== 校准集曲线 ===")
for f in sorted(glob.glob("outputs/heldout/calib_tau*.jsonl")):
    rows=load(f); n=len(rows)
    acc=sum(r["judge"]=="CORRECT" for r in rows)/n
    k=sum(r["k"] for r in rows)/n
    print(f"  τ={f.split('tau')[1][:4]}  acc={acc:.1%}  k={k:.1f}")

a=load("outputs/heldout/test_tau0.00.jsonl"); b=load("outputs/heldout/test_tau0.45.jsonl")
print("\n=== 验证集 ===")
for name,rows in (("无门",a),("τ=0.45",b)):
    n=len(rows); acc=sum(r["judge"]=="CORRECT" for r in rows)/n
    tok=sum(r["input_tokens"] for r in rows)/n
    print(f"  {name:8} acc={acc:.1%} ({sum(r['judge']=='CORRECT' for r in rows)}/{n})  k={sum(r['k'] for r in rows)/n:.1f}  tokens={tok:.0f}")

imp=deg=0
for x,y in zip(b,a):
    bx=x["judge"]=="CORRECT"; by=y["judge"]=="CORRECT"
    if bx and not by: imp+=1
    if by and not bx: deg+=1
nn=imp+deg; kk=min(imp,deg)
p=1.0 if nn==0 else min(1, 2*sum(math.comb(nn,i) for i in range(0,kk+1))/2**nn)
print(f"\n配对：门控更好 {imp} 题 / 更差 {deg} 题 / p={p:.2f}")

print("\n分题型（无门 vs τ=0.45）：")
bt=defaultdict(lambda:[0,0,0])
for x,y in zip(b,a):
    bt[x["qtype"]][1]+=1
    bt[x["qtype"]][2]+= y["judge"]=="CORRECT"
    bt[x["qtype"]][0]+= x["judge"]=="CORRECT"
for t,(c1,tot,c2) in sorted(bt.items()):
    print(f"  {t:<28} 无门 {c2}/{tot}   τ=.45 {c1}/{tot}")

import json, math, glob
from collections import defaultdict
files = sorted(glob.glob("outputs/gate_tau*.jsonl"))
data = {}
for f in files:
    tau = float(f.split("gate_tau")[1].replace(".jsonl",""))
    rows = [json.loads(l) for l in open(f,encoding="utf-8") if l.strip()]
    data[tau] = rows
print(f"{'τ':<7}{'准确率':<10}{'平均k':<8}{'均tokens':<11}{'每题成本比'}")
base_tok = sum(r['input_tokens'] for r in data[0.0])/len(data[0.0])
for tau in sorted(data):
    rows=data[tau]; n=len(rows)
    acc=sum(r['judge']=="CORRECT" for r in rows)/n
    tok=sum(r['input_tokens'] for r in rows)/n
    print(f"{tau:<7.2f}{acc:<10.1%}{sum(r['k'] for r in rows)/n:<8.1f}{tok:<11.0f}{tok/base_tok:.0%}")

def mc(a,b):
    ob=oa=0
    for x,y in zip(a,b):
        ca=x['judge']=="CORRECT"; cb=y['judge']=="CORRECT"
        if ca and not cb: ob+=1
        if cb and not ca: oa+=1
    n=oa+ob; k=min(oa,ob)
    p=1.0 if n==0 else min(1, 2*sum(math.comb(n,i) for i in range(0,k+1))/2**n)
    return ob,oa,p
print("\n配对比较（vs 不设门 τ=0）：")
for tau in [0.55,0.60,0.65]:
    ob,oa,p = mc(data[tau], data[0.0])
    print(f"  τ={tau:.2f}: 门控后变差 {ob} 题 / 变好 {oa} 题 / p={p:.3f}")

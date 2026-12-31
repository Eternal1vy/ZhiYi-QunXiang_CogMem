import json, math, glob
files = sorted(glob.glob("outputs/gate_tau*.jsonl"))
data = {float(f.split("gate_tau")[1].replace(".jsonl","")): [json.loads(l) for l in open(f,encoding="utf-8") if l.strip()] for f in files}
base = data[0.0]
print(f"{'τ':<7}{'准确率':<10}{'平均k':<8}{'tokens':<9}{'成本比':<8}{'vs 无门'}")
for tau in sorted(data):
    rows=data[tau]; n=len(rows)
    acc=sum(r['judge']=="CORRECT" for r in rows)/n
    tok=sum(r['input_tokens'] for r in rows)/n
    if tau==0: delta="—"
    else:
        imp=deg=0
        for x,y in zip(rows, base):
            a=x['judge']=="CORRECT"; b=y['judge']=="CORRECT"
            if a and not b: imp+=1
            if b and not a: deg+=1
        k=min(imp,deg); nn=imp+deg
        p=1.0 if nn==0 else min(1, 2*sum(math.comb(nn,i) for i in range(0,k+1))/2**nn)
        delta=f"+{imp}/-{deg} (p={p:.2f})"
    print(f"{tau:<7.2f}{acc:<10.1%}{sum(r['k'] for r in rows)/n:<8.1f}{tok:<9.0f}{tok/sum(r2['input_tokens'] for r2 in base)*len(base):<8.0%}{delta}")

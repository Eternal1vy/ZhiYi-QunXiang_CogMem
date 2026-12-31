import json, math
def load(p): return {r["qid"]: r for r in (json.loads(l) for l in open(p,encoding="utf-8") if l.strip())}
b2 = load("outputs/qa_b2_k10_v2.jsonl"); b1 = load("outputs/qa_b1_60k_v2.jsonl")

def wilson(k, n, z=1.96):
    p = k/n; d = 1 + z*z/n
    c = (p + z*z/(2*n))/d
    h = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))/d
    return c-h, c+h

for name, rows in [("B2", b2), ("B1", b1)]:
    k = sum(r["judge_result"]=="CORRECT" for r in rows.values()); n=len(rows)
    lo,hi = wilson(k,n)
    print(f"{name}: {k}/{n} = {k/n:.1%}   95%CI [{lo:.1%}, {hi:.1%}]")

# McNemar（配对）
both=only_b2=only_b1=neither=0
for q in b2:
    a = b2[q]["judge_result"]=="CORRECT"; b = b1[q]["judge_result"]=="CORRECT"
    if a and b: both+=1
    elif a: only_b2+=1
    elif b: only_b1+=1
    else: neither+=1
print(f"\n配对表：都对 {both} | 只B2对 {only_b2} | 只B1对 {only_b1} | 都错 {neither}")
# 精确二项检验（双尾）用于 McNemar
n_disc = only_b2 + only_b1
k = min(only_b2, only_b1)
p = sum(math.comb(n_disc,i) for i in range(0, k+1)) / (2**n_disc) * 2 if n_disc else 1
print(f"不一致对 {n_disc} 对，McNemar 精确双尾 p ≈ {min(p,1):.3f}")

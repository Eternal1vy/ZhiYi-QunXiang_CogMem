import json
rows=[json.loads(l) for l in open(r"outputs/dryrun.jsonl",encoding="utf-8")]
print("行数",len(rows))
r=[x for x in rows if x["condition"]=="B2"][0]
for k,v in r.items():
    s=str(v)
    print(f"{k:18} {s[:70]}")
print("\n截断字段统计:", {x["truncated"] for x in rows})

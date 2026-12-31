import synth, json
items = synth.make_items(30, sessions_per=60)
open("data/synth_30.json","w",encoding="utf-8").write(json.dumps(items, ensure_ascii=False, indent=1))
tok = sum(len(t["content"]) for s in items[0]["sessions"] for t in s["turns"])//4
print("单题约", tok, "tokens；题数", len(items))

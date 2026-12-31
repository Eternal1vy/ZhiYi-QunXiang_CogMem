"""探测一个 OpenAI 兼容的 /embeddings 端点是否可用，并打印向量维度。

用法（PowerShell）：
  $env:COGMEM_EMBED_BASE="https://api.siliconflow.cn/v1"
  $env:COGMEM_EMBED_MODEL="BAAI/bge-m3"
  $env:COGMEM_EMBED_KEY="sk-..."
  python probe_embedding.py

也可以直接传参数：
  python probe_embedding.py --base ... --model ... --key ...
"""
from __future__ import annotations

import argparse

from embed import ApiEmbedder


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base")
    ap.add_argument("--model")
    ap.add_argument("--key")
    args = ap.parse_args()

    try:
        e = ApiEmbedder(args.base, args.model, args.key)
    except Exception as exc:
        print(f"[FAIL] 配置不全：{exc}")
        return

    print(f"endpoint: {e.base}/embeddings")
    print(f"model   : {e.model}")
    try:
        v = e.encode("我上次说搬家花了多久")
    except Exception as exc:
        print(f"[FAIL] 请求失败：{exc}")
        return

    print(f"[OK] 维度 {len(v)}，前 5 维 {[round(x,4) for x in v[:5]]}")


if __name__ == "__main__":
    main()

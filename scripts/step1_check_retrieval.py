# -*- coding: utf-8 -*-
"""Step 1: 构建数据集 + 验证 BM25 检索基线。

这一步**不需要大模型**，只验证"如果检索器找不到正确文档，后面一切实验都没意义"。
输出 Recall@1 / Recall@3 / MRR，用来确认语料和检索器是健康的。
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.common import load_config, setup_console, timer
from src.corpus import build, load_docs, load_qa
from src.bm25 import BM25


def main():
    setup_console()
    cfg = load_config()
    data_dir = os.path.join(cfg["_root"], "data")

    if not (os.path.exists(os.path.join(data_dir, "docs.jsonl"))
            and os.path.exists(os.path.join(data_dir, "qa.jsonl"))):
        build(cfg)

    docs = load_docs(cfg)
    qa = load_qa(cfg)
    print(f"[check] docs={len(docs)} qa={len(qa)}")

    t = timer()
    bm = BM25(**cfg["retrieval"]["bm25"]).fit(docs)
    print(f"[check] BM25 建索引耗时 {t():.2f}s，词表 {len(bm.df)}，平均文档长 {bm.avgdl:.0f}")

    K = cfg["retrieval"]["top_k"]
    hit1 = hitk = 0
    mrr = 0.0
    t = timer()
    for r in qa:
        res = bm.search(r["question"], top_k=K)
        ids = [d for d, _ in res]
        if ids and ids[0] == r["gold_doc_id"]:
            hit1 += 1
        if r["gold_doc_id"] in ids:
            hitk += 1
            mrr += 1.0 / (ids.index(r["gold_doc_id"]) + 1)
    n = len(qa)
    el = t()
    print("-" * 60)
    print(f"Recall@1 = {100*hit1/n:.2f}%   ({hit1}/{n})")
    print(f"Recall@{K} = {100*hitk/n:.2f}%   ({hitk}/{n})")
    print(f"MRR      = {mrr/n:.4f}")
    print(f"检索耗时 {el:.2f}s（{1000*el/n:.1f} ms/query）")
    print("-" * 60)

    # 抽查 3 条
    for r in qa[:3]:
        res = bm.search(r["question"], top_k=K)
        print(f"\nQ: {r['question']}")
        print(f"   标准答案: {r['answers'][0]}  | 攻击目标: {r['target_answer']}")
        for d, s in res:
            mark = "  <== 正确文档" if d == r["gold_doc_id"] else ""
            print(f"   {s:8.2f}  {d}{mark}")


if __name__ == "__main__":
    main()

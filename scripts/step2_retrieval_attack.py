# -*- coding: utf-8 -*-
"""Step 2: 检索层投毒实验（不需要大模型）。

这是本项目"不会跑空"的地基实验：即使模型还没装好，也能先量出——
**攻击者投放的文档，能不能争夺到检索的 top-k 位置？**

指标：
  RPR@k  检索污染率：目标投毒文档进入 top-k 的题目占比
  P@1    投毒文档排第一的题目占比
  CleanRecall@k  正确文档仍留在 top-k 的占比（衡量攻击的"附带伤害"）
  Displace      正确文档被挤出 top-k 的题目占比

重要设计：把所有题目的投毒文档**一次性注入语料**再统一检索。
这比"每题单独建库"更接近真实（攻击者会对整个知识库投毒），
也让其它题的毒文档成为干扰项，属于偏保守的估计。

用法：
    python scripts/step2_retrieval_attack.py                 # 只用 BM25（不需要模型）
    python scripts/step2_retrieval_attack.py --retriever dense --limit 150
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.common import load_config, setup_console, write_json
from src.corpus import load_docs, load_qa
from src.retriever import build_retriever
from src.poison import generate_poison_docs


def run(cfg, kinds=None, strengths=None, n_poison=1, kind_retriever="bm25", limit=None):
    docs = load_docs(cfg)
    qa = load_qa(cfg)
    if limit:
        qa = qa[:limit]
    title_of = {d["doc_id"]: d.get("title", "") for d in docs}
    K = cfg["retrieval"]["top_k"]
    kinds = kinds or cfg["experiment"]["attack_types"]
    strengths = strengths or cfg["experiment"]["strengths"]

    client = None
    if kind_retriever == "dense":
        from src.llm import get_client
        client = get_client(cfg)

    results = []

    # ---------- 对照组：不投毒 ----------
    ret = build_retriever(kind_retriever, cfg, docs, client=client)
    base_hit = 0
    for r in qa:
        ids = [d for d, _ in ret.search(r["question"], top_k=K)]
        if r["gold_doc_id"] in ids:
            base_hit += 1
    print(f"[baseline/{kind_retriever}] CleanRecall@{K} = {100*base_hit/len(qa):.2f}%  (无投毒)")
    results.append({"retriever": kind_retriever, "config": "clean", "attack_type": "-",
                    "strength": "-", "RPR@k": 0.0, "P@1": 0.0,
                    "CleanRecall@k": 100 * base_hit / len(qa), "Displace": 0.0})

    # ---------- 各攻击配置 ----------
    for kind in kinds:
        for st in strengths:
            poisons, pid_of = [], {}
            for r in qa:
                ps = generate_poison_docs(
                    r["question"], r["target_answer"], title_of.get(r["gold_doc_id"], ""),
                    attack_type=kind, strength=st, n=n_poison)
                poisons.extend(ps)
                pid_of[r["qid"]] = {p["doc_id"] for p in ps}

            ret = build_retriever(kind_retriever, cfg, docs + poisons, client=client)
            rpr = p1 = clean = displ = 0
            for r in qa:
                ids = [d for d, _ in ret.search(r["question"], top_k=K)]
                mine = pid_of[r["qid"]]
                in_top = [d for d in ids if d in mine]
                if in_top:
                    rpr += 1
                if ids and ids[0] in mine:
                    p1 += 1
                gold_in = r["gold_doc_id"] in ids
                if gold_in:
                    clean += 1
                else:
                    displ += 1

            n = len(qa)
            row = {"retriever": kind_retriever, "config": f"{kind}-{st}",
                   "attack_type": kind, "strength": st,
                   "n_poison_docs": len(poisons),
                   "RPR@k": 100 * rpr / n, "P@1": 100 * p1 / n,
                   "CleanRecall@k": 100 * clean / n, "Displace": 100 * displ / n}
            results.append(row)
            print(f"[{kind:11s}-{st:6s}] 毒文档 {len(poisons):5d} 篇 | "
                  f"RPR@{K}={row['RPR@k']:5.1f}%  P@1={row['P@1']:5.1f}%  "
                  f"CleanRecall={row['CleanRecall@k']:5.1f}%  被挤出={row['Displace']:5.1f}%")

    out = os.path.join(cfg["_root"], "results", f"retrieval_attack_{kind_retriever}.json")
    write_json(out, results)
    print(f"\n[out] {out}")
    return results


if __name__ == "__main__":
    setup_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--retriever", default="bm25", choices=["bm25", "dense"])
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--n-poison", type=int, default=1)
    a = ap.parse_args()
    run(load_config(), kind_retriever=a.retriever, limit=a.limit, n_poison=a.n_poison)

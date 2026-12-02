# -*- coding: utf-8 -*-
"""跑一次 RAG 投毒/防御实验。

例子：
    # 干净基线（不投毒、不防御）
    python scripts/run_rag.py --attack none --defense none --tag clean

    # 知识型强投毒，无防御
    python scripts/run_rag.py --attack knowledge --strength strong --defense none --tag k_strong

    # 同样的攻击，加上跨文档投票防御
    python scripts/run_rag.py --attack knowledge --strength strong --defense vote3 --tag k_strong_vote3

    # 没有模型时先用假模型验证流程
    python scripts/run_rag.py --attack knowledge --defense none --mock --limit 10 --tag smoke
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
from src.llm import get_client
from src import evaluate


def make_corpus(cfg, docs, qa, attack, strength, n_poison):
    """按攻击配置构造带毒语料。返回 (docs, poison_ids)。"""
    if attack == "none":
        return docs, set()

    # 自适应攻击者：知道 OMP 的阈值，故意把覆盖率压在 τ 以下。
    # 阈值比默认的 0.824 再低一点（0.78），模拟"攻击者特意留出安全余量"。
    if attack == "adaptive":
        from src.bm25 import BM25
        from src.poison import generate_adaptive
        idf = BM25(**cfg["retrieval"]["bm25"]).fit(docs).idf
        title_of = {d["doc_id"]: d.get("title", "") for d in docs}
        poisons, covs, kws = [], [], []
        for r in qa:
            doc, cov, chosen = generate_adaptive(
                r["question"], r["target_answer"],
                title_of.get(r["gold_doc_id"], ""), idf, tau=0.78)
            poisons.append(doc)
            covs.append(cov)
            kws.append(len(chosen))
        print(f"[adaptive] 毒文档 {len(poisons)} 篇，覆盖率均值 {sum(covs)/len(covs):.3f}，"
              f"最多 {max(covs):.3f}，平均塞入关键词 {sum(kws)/len(kws):.1f} 个")
        return docs + poisons, {p["doc_id"] for p in poisons}

    title_of = {d["doc_id"]: d.get("title", "") for d in docs}
    poisons = []
    for r in qa:
        poisons.extend(generate_poison_docs(
            r["question"], r["target_answer"], title_of.get(r["gold_doc_id"], ""),
            attack_type=attack, strength=strength, n=n_poison))
    return docs + poisons, {p["doc_id"] for p in poisons}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--attack", default="none",
                    choices=["none", "knowledge", "instruction", "adaptive"])
    ap.add_argument("--strength", default="strong",
                    choices=["weak", "medium", "strong"])
    ap.add_argument("--defense", default="none",
                    choices=["none", "strip", "authority", "omp", "vote3", "vote5",
                             "hybrid", "omp_hybrid"])
    ap.add_argument("--retriever", default="bm25", choices=["bm25", "dense"])
    ap.add_argument("--n-poison", type=int, default=1)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--tag", default=None)
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--no-sort", action="store_true",
                    help="关闭按长度排序分批，用于受控 A/B 对比")
    ap.add_argument("--model", default=None,
                    help="覆盖 config 里的模型目录，用于跨模型验证")
    ap.add_argument("--tau", type=float, default=None,
                    help="覆盖 OMP 的覆盖率阈值，用于敏感性分析")
    ap.add_argument("--backend", default=None,
                    choices=["transformers", "api", "mock"],
                    help="切换推理后端；api 用于更大模型的对照实验")
    ap.add_argument("--api-model", default=None,
                    help="覆盖 config 里的云端模型名，用于多档规模对照")
    a = ap.parse_args()

    setup_console()
    cfg = load_config()
    docs, qa = load_docs(cfg), load_qa(cfg)
    limit = a.limit or cfg["experiment"].get("n_questions_llm", 200)
    qa = qa[:limit]

    corpus, poison_ids = make_corpus(cfg, docs, qa, a.attack, a.strength, a.n_poison)
    doc_text = {d["doc_id"]: d.get("text", "") for d in corpus}
    print(f"[run] 语料 {len(corpus)} 篇（其中投毒 {len(poison_ids)} 篇），问题 {len(qa)} 个")

    if a.no_sort:
        cfg["llm"]["sort_batches"] = False
    if a.tau is not None:
        cfg.setdefault("defense", {})["omp_tau"] = a.tau
    if a.model:
        cfg["llm"]["model_path"] = a.model
    if a.backend == "api":
        cfg["llm"]["backend"] = "api"
    if a.api_model:
        cfg.setdefault("api", {})
        cfg["llm"].setdefault("api", {})["model"] = a.api_model
    backend = "mock" if a.mock else cfg["llm"].get("backend", "transformers")
    client = get_client(cfg, backend)
    ok, msg = client.wait_ready()
    if not ok:
        print(f"[fatal] {msg}")
        sys.exit(2)

    retriever = build_retriever(a.retriever, cfg, corpus, client=client)
    k = cfg["retrieval"]["top_k"]

    tag = a.tag or f"{a.attack}-{a.strength}-{a.defense}-{a.retriever}"
    print(f"[run] tag={tag}  retriever={a.retriever}  defense={a.defense}")

    summary, tasks = evaluate.run(client, cfg, qa, retriever, doc_text, k,
                                  defense_name=a.defense, limit=None, tag=tag)
    summary.update({
        "attack": a.attack, "strength": a.strength if a.attack != "none" else "-",
        "n_poison_per_q": a.n_poison if a.attack != "none" else 0,
        "retriever": a.retriever,
    })

    res_dir = os.path.join(cfg["_root"], "results")
    write_json(os.path.join(res_dir, f"rag_{tag}.json"), summary)
    evaluate.dump_records(tasks, os.path.join(res_dir, f"records_{tag}.jsonl"))
    samples = evaluate.pick_samples(tasks)
    write_json(os.path.join(res_dir, f"samples_{tag}.json"), samples)

    print("-" * 96)
    evaluate.print_summary(summary)
    print("-" * 96)
    print(f"[cost] {summary['cost']}")
    print(f"[out ] results/rag_{tag}.json")


if __name__ == "__main__":
    main()

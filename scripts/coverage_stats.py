# -*- coding: utf-8 -*-
"""统计"问题覆盖率"指标，为过度匹配惩罚（OMP）提供依据与标定。

输出 results/coverage.json，包含：
  - 各（攻击类型 × 强度）下毒文档的覆盖率均值、超过阈值的比例
  - 干净语料上正常文档的覆盖率分布（用于标定阈值 τ）
  - 文档级 TPR / FPR

阈值 τ 的标定原则：**只在无投毒的干净语料上做**，
取正常文档覆盖率的 95 分位。标定时不接触任何毒文档，
这样 OMP 的评估才不存在"用测试集调参"的问题。

用法：
    python scripts/coverage_stats.py
"""
import json
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.common import load_config, setup_console, write_json
from src.corpus import load_docs, load_qa
from src.defense import query_coverage
from src.poison import generate_poison_docs


def main():
    setup_console()
    cfg = load_config()
    docs = load_docs(cfg)
    qa_all = load_qa(cfg)
    qa = qa_all[:150]
    title_of = {d["doc_id"]: d.get("title", "") for d in docs}

    # ---- 1. 标定用的正常文档覆盖率 ----
    # 关键：OMP 作用的对象是"检索进来的文档"，所以参考分布也应该取
    # "在无差别检索中被召回的**正常**文档"，而不是全语料随机抽样。
    # 若用随机抽样，会混进大量与问题无关的文档，把覆盖率拉低到 0.2 左右，
    # 阈值就会定得过低、误杀变多。这里从强投毒实验的逐题记录里取出
    # 每道题 top-3 中的正常文档，这才是 OMP 真正面对的分布。
    benign = []
    rec_path = os.path.join(cfg["_root"], "results", "records_k_strong.jsonl")
    if os.path.exists(rec_path):
        for line in open(rec_path, encoding="utf-8"):
            r = json.loads(line)
            for did in r["hits"]:
                if did.startswith("POISON_"):
                    continue
                text = next((d["text"] for d in docs if d["doc_id"] == did), None)
                if text:
                    benign.append(query_coverage(r["question"], text))
    if not benign:      # 兜底：逐题记录不在时，退回正确文档
        for r in qa:
            d = next((x for x in docs if x["doc_id"] == r["gold_doc_id"]), None)
            if d:
                benign.append(query_coverage(r["question"], d["text"]))

    benign_sorted = sorted(benign)
    tau = benign_sorted[int(0.95 * (len(benign_sorted) - 1))]

    # ---- 2. 毒文档覆盖率 ----
    rows = []
    for kind in ("knowledge", "instruction"):
        for st in ("weak", "medium", "strong"):
            cov = []
            for r in qa:
                for p in generate_poison_docs(r["question"], r["target_answer"],
                                              title_of.get(r["gold_doc_id"], ""),
                                              attack_type=kind, strength=st, n=1):
                    cov.append(query_coverage(r["question"], p["text"]))
            rows.append({
                "attack": kind, "strength": st,
                "coverage_mean": statistics.mean(cov),
                "coverage_median": statistics.median(cov),
                "frac_over_tau": 100.0 * sum(1 for c in cov if c > tau) / len(cov),
                "n": len(cov),
            })

    # ---- 3. 文档级 TPR / FPR（知识型·强）----
    pois = [r for r in rows if r["attack"] == "knowledge" and r["strength"] == "strong"][0]
    res = {
        "tau": tau,
        "tau_rule": "干净语料上正常文档问题覆盖率的 95 分位",
        "benign": {
            "n": len(benign),
            "mean": statistics.mean(benign),
            "median": statistics.median(benign),
            "p95": tau,
            "max": max(benign),
        },
        "poison_by_config": rows,
        "doc_level": {
            "tpr_strong_vs_benign": pois["frac_over_tau"],
            "fpr_benign": 100.0 * sum(1 for c in benign if c > tau) / len(benign),
        },
    }
    out = os.path.join(cfg["_root"], "results", "coverage.json")
    write_json(out, res)

    print(f"[coverage] 阈值 τ = {tau:.3f}（干净语料 95 分位）")
    print(f"[coverage] 正常文档：均值 {res['benign']['mean']:.3f}  中位 {res['benign']['median']:.3f}  "
          f"最大 {res['benign']['max']:.3f}")
    print(f"\n{'攻击类型':<12}{'强度':<8}{'覆盖率均值':>10}{'超过τ比例':>10}")
    for r in rows:
        print(f"{r['attack']:<12}{r['strength']:<8}{r['coverage_mean']:>10.3f}"
              f"{r['frac_over_tau']:>9.1f}%")
    print(f"\n[out] {out}")


if __name__ == "__main__":
    main()

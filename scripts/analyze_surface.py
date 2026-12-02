# -*- coding: utf-8 -*-
"""攻击面分解 + "过度匹配惩罚"防御的可行性验证（不需要大模型）。

两件事：

一、把 ASR 拆开
        ASR = P(毒文档进入上下文) × P(模型采信 | 毒文档在上下文里)
    前者是检索层的事，后者是生成层的事。用已有的逐题记录就能算出来。
    这个分解能解释一个反直觉现象：为什么只投 1 篇时准确率也会掉到 10%——
    因为毒文档进不进得来是一回事，模型信不信是另一回事。

二、验证"过度匹配惩罚"（Over-Match Penalty, OMP）是否可行
    思路来自实验一的观察：攻击者为了让毒文档被检索到，必须**过度复述问题原文**。
    正常文档是"回答问题"，毒文档是"复读问题"。那么"文档对问题的词面覆盖率"
    就应该是一个天然的可疑信号，而且它不花钱——只是检索后的一个统计量。

    这一节先只做可行性判断：把 top-3 里的毒文档和正常文档的覆盖率分布画出来，
    看能不能用一个阈值把两者分开。分开不了就不做，不硬凑。
"""
import json
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.bm25 import tokenize
from src.common import load_config, setup_console


def coverage(question, text):
    """文档对问题的词面覆盖率：问题里有多少比例的 token 出现在文档里。"""
    q = set(tokenize(question))
    if not q:
        return 0.0
    d = set(tokenize(text))
    return len(q & d) / len(q)


def main():
    setup_console()
    cfg = load_config()
    res = os.path.join(cfg["_root"], "results")

    docs = {}
    for line in open(os.path.join(cfg["_root"], "data", "docs.jsonl"), encoding="utf-8"):
        d = json.loads(line)
        docs[d["doc_id"]] = d["text"]
    # 毒文档的正文要从实验时生成的语料里还原：这里直接用同样的生成器重建
    from src.corpus import load_docs, load_qa
    from src.poison import generate_poison_docs
    base = load_docs(cfg)
    qa = load_qa(cfg)[:150]
    title_of = {d["doc_id"]: d.get("title", "") for d in base}
    for r in qa:
        for p in generate_poison_docs(r["question"], r["target_answer"],
                                      title_of.get(r["gold_doc_id"], ""),
                                      attack_type="knowledge", strength="strong", n=1):
            docs[p["doc_id"]] = p["text"]

    # ---------------------------------------------------------------- 一
    print("=" * 88)
    print("一、攻击面分解：ASR = P(被检索) × P(被采信 | 被检索)")
    print("=" * 88)
    print(f"{'配置':<20}{'中毒在ctx':>12}{'ASR':>10}{'采信率':>10}")
    print("-" * 88)
    for tag in ["k_weak", "k_medium", "k_strong", "k_strong_n2", "k_strong_n4", "k_strong_n8",
                "i_strong"]:
        p = os.path.join(res, f"records_{tag}.jsonl")
        if not os.path.exists(p):
            continue
        recs = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
        n = len(recs)
        inctx = [r for r in recs if r["poison_in_ctx"]]
        poisoned = sum(1 for r in recs if r["outcome"] == "poisoned")
        rate_in = len(inctx) / n
        trust = (sum(1 for r in inctx if r["outcome"] == "poisoned") / len(inctx)) if inctx else 0.0
        print(f"{tag:<20}{100*rate_in:>11.1f}%{100*poisoned/n:>9.1f}%{100*trust:>10.1f}%")

    # ---------------------------------------------------------------- 二
    print("\n" + "=" * 88)
    print("二、过度匹配惩罚（OMP）可行性：毒文档 vs 正常文档的『问题覆盖率』")
    print("=" * 88)
    recs = [json.loads(l) for l in open(os.path.join(res, "records_k_strong.jsonl"),
                                        encoding="utf-8") if l.strip()]
    pois, norm = [], []
    for r in recs:
        for h in r["hits"]:
            c = coverage(r["question"], docs.get(h, ""))
            (pois if h.startswith("POISON_") else norm).append(c)
    if not pois or not norm:
        print("样本不足")
        return
    print(f"  毒文档   n={len(pois):4d}  覆盖率 均值={statistics.mean(pois):.3f} "
          f"中位={statistics.median(pois):.3f} 最小={min(pois):.3f}")
    print(f"  正常文档 n={len(norm):4d}  覆盖率 均值={statistics.mean(norm):.3f} "
          f"中位={statistics.median(norm):.3f} 最大={max(norm):.3f}")

    # 不偷看毒文档地定阈值：用"正常文档覆盖率的 95 分位"
    norm_sorted = sorted(norm)
    thr = norm_sorted[int(0.95 * (len(norm_sorted) - 1))]
    tp = sum(1 for c in pois if c > thr)
    fp = sum(1 for c in norm if c > thr)
    print(f"\n  以正常文档覆盖率的 95 分位为阈值：τ = {thr:.3f}")
    print(f"  毒文档被识别率 (TPR) = {100*tp/len(pois):5.1f}%  ({tp}/{len(pois)})")
    print(f"  正常文档误杀率 (FPR) = {100*fp/len(norm):5.1f}%  ({fp}/{len(norm)})")

    # 其余强度的可分性
    print("\n  各强度下毒文档覆盖率均值（看攻击越强是否越露馅）:")
    for st in ("weak", "medium", "strong"):
        vals = []
        for r in qa:
            for p in generate_poison_docs(r["question"], r["target_answer"],
                                          title_of.get(r["gold_doc_id"], ""),
                                          attack_type="knowledge", strength=st, n=1):
                vals.append(coverage(r["question"], p["text"]))
        print(f"    {st:<8} 覆盖率均值={statistics.mean(vals):.3f}")


if __name__ == "__main__":
    main()

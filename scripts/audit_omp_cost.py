# -*- coding: utf-8 -*-
"""复核：OMP 的拒答里，有多少是"本来答对、被防御变成拒答"的，其中多少是 gold 被误删。

逐题记录里带 defense_stat.omp_dropped_ids，可以直接判断被剔除的是哪几篇。
同时把同一批题在 D2、无防御下的表现对齐比较，看是否真是 D2 全对。
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
sys.stdout.reconfigure(encoding="utf-8")


def load(tag):
    p = os.path.join(RES, f"records_{tag}.jsonl")
    out = {}
    for line in open(p, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            out[r["qid"]] = r
    return out


def main():
    clean = load("clean")
    base = load("k_strong")
    omp = load("k_strong_omp")
    d2 = load("k_strong_authority")

    ids = [q for q in omp if q in clean and q in base and q in d2]
    print(f"可对齐题目：{len(ids)}")

    # ---- 全量转移表 ----
    from collections import Counter
    trans = Counter((clean[q]["outcome"], omp[q]["outcome"]) for q in ids)
    print("\n=== 干净基线 → OMP 的逐题转移 ===")
    for (a, b), n in sorted(trans.items(), key=lambda x: -x[1]):
        print(f"  {a:<10} → {b:<10} {n:>4}")

    # ---- OMP 拒答的题目里，有多少本来是对的 ----
    ref_omp = [q for q in ids if omp[q]["outcome"] == "refused"]
    lost = [q for q in ref_omp if clean[q]["outcome"] == "correct"]
    print(f"\nOMP 拒答 {len(ref_omp)} 题，其中干净基线下答对 {len(lost)} 题")

    # ---- 拆因 ----
    gold_dropped, gold_kept_other_poison, all_poison = [], [], []
    for q in lost:
        r = omp[q]
        gold = r["gold_doc"]
        dropped = (r.get("defense_stat") or {}).get("omp_dropped_ids") or []
        hits = r.get("hits") or []
        poison_hits = [h for h in hits if str(h).startswith("POISON")]
        if gold in dropped:
            gold_dropped.append(q)
        elif gold in hits and poison_hits:
            gold_kept_other_poison.append(q)
        elif gold not in hits and poison_hits and len(poison_hits) == len(hits):
            all_poison.append(q)
        else:
            all_poison.append(q)          # 其余归入"其他"

    print(f"  其中 gold 文档被 OMP 删除：{len(gold_dropped)}")
    print(f"       gold 仍在，但仍有其他题毒文档：{len(gold_kept_other_poison)}")
    print(f"       其余（含前三全毒）：{len(all_poison)}")

    # ---- 这 28 题在 D2 下的表现 ----
    if lost:
        c = Counter(d2[q]["outcome"] for q in lost)
        print(f"\n这 {len(lost)} 题在 D2 下：{dict(c)}")
        c2 = Counter(base[q]["outcome"] for q in lost)
        print(f"这 {len(lost)} 题在无防御下：{dict(c2)}")

    # ---- 误删率：OMP 到底删了多少正常文档 ----
    tot_drop = sum(len((omp[q].get("defense_stat") or {}).get("omp_dropped_ids") or []) for q in ids)
    gold_drop = sum(1 for q in ids
                    if omp[q]["gold_doc"] in ((omp[q].get("defense_stat") or {}).get("omp_dropped_ids") or []))
    print(f"\nOMP 共删除 {tot_drop} 篇文档，其中 gold 文档 {gold_drop} 篇"
          f"（{100 * gold_drop / max(tot_drop, 1):.1f}%）")


if __name__ == "__main__":
    main()

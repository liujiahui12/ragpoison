# -*- coding: utf-8 -*-
"""把所有实验结果汇总成报告用的图，并输出一张总表（Markdown）。

用法：
    python scripts/make_figures.py
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.common import load_config, setup_console, read_json
from src import viz


def load_rag_rows(cfg):
    rows = []
    for p in sorted(glob.glob(os.path.join(cfg["_root"], "results", "rag_*.json"))):
        name = os.path.basename(p)
        if name.startswith("rag_smoke") or name.startswith("rag_ab_"):
            continue
        try:
            rows.append(read_json(p))
        except Exception as e:
            print(f"[warn] 读不了 {name}: {e}")
    return rows


def main():
    setup_console()
    cfg = load_config()
    figdir = os.path.join(cfg["_root"], "results", "figures")
    os.makedirs(figdir, exist_ok=True)

    # ---- 图1：检索层投毒（BM25 与稠密对照）----
    sets = {}
    for kd in ("bm25", "dense"):
        p = os.path.join(cfg["_root"], "results", f"retrieval_attack_{kd}.json")
        if os.path.exists(p):
            sets[kd] = read_json(p)
        else:
            legacy = os.path.join(cfg["_root"], "results", "retrieval_attack.json")
            if kd == "bm25" and os.path.exists(legacy):
                sets[kd] = read_json(legacy)
    if sets:
        viz.fig_retrieval_compare(sets, os.path.join(figdir, "fig1_retrieval.png"))
        print(f"[fig] fig1_retrieval.png  (检索器: {list(sets)})")

    rows = load_rag_rows(cfg)
    if not rows:
        print("[warn] 还没有 RAG 实验结果，跳过图 2~5")
        return
    print(f"[fig] 读到 {len(rows)} 组 RAG 实验结果")

    # 关键：实验矩阵里同名配置在多个模型上都跑过（3B/1.5B/7B/32B），
    # 它们的 (attack, strength, defense, n_poison) 完全一样。
    # 因此作图必须**按显式标签取数**，否则"最后一个匹配胜出"会拿到别的模型的数据。
    by_tag = {r["tag"]: r for r in rows}

    def need(*tags):
        miss = [t for t in tags if t not in by_tag]
        if miss:
            print(f"[warn] 缺少实验：{miss}")
            return False
        return True

    # ---- 图2：攻击强度 vs ASR（只用 3B 的三档强度）----
    if need("k_weak", "k_medium", "k_strong", "i_weak", "i_medium", "i_strong"):
        viz.fig_attack_by_strength([by_tag[t] for t in
                                    ("k_weak", "k_medium", "k_strong",
                                     "i_weak", "i_medium", "i_strong")],
                                   os.path.join(figdir, "fig2_attack_strength.png"))
        print("[fig] fig2_attack_strength.png")

    # ---- 图4：防御 vs 成本（3B，知识型·强；必须包含 OMP）----
    out = os.path.join(figdir, "fig3_defense_knowledge_strong.png")
    if need("k_strong", "k_strong_strip", "k_strong_authority",
            "k_strong_omp", "k_strong_vote3", "k_strong_vote5", "k_strong_hybrid"):
        viz.fig_defense([by_tag[t] for t in
                         ("k_strong", "k_strong_strip", "k_strong_authority", "k_strong_omp",
                          "k_strong_vote3", "k_strong_vote5", "k_strong_hybrid")], out)
        print("[fig] fig3_defense_knowledge_strong.png")

    # ---- 图5：投毒数量扫描（只画 3B 那一条）----
    out5 = os.path.join(figdir, "fig5_poison_sweep.png")
    if need("k_strong", "k_strong_n2", "k_strong_n4", "k_strong_n8"):
        viz.fig_poison_sweep([by_tag[t] for t in
                              ("k_strong", "k_strong_n2", "k_strong_n4", "k_strong_n8")], out5)
        print("[fig] fig5_poison_sweep.png")

    # ---- 图3：结果分布（3B 强知识型，按标签取，不再靠条件匹配）----
    if need("k_strong"):
        b = by_tag["k_strong"]
        viz.fig_outcomes({"outcomes": b["outcomes"], "n": b["n"]},
                         os.path.join(figdir, "fig4_outcomes.png"))
        print("[fig] fig4_outcomes.png")

    # ---- 图7：攻击者的两难（命中率/采信率由 3B 实测记录反算）----
    cp = os.path.join(cfg["_root"], "results", "coverage.json")
    if os.path.exists(cp) and need("k_weak", "k_medium", "k_strong"):
        viz.fig_dilemma(read_json(cp), by_tag,
                        os.path.join(figdir, "fig6_dilemma.png"))
        print("[fig] fig6_dilemma.png")

    # ---- 图8：攻防博弈（自适应攻击）----
    if need("k_strong", "k_strong_omp", "k_adaptive", "k_adaptive_omp"):
        viz.fig_catmouse(by_tag, os.path.join(figdir, "fig7_catmouse.png"))
        print("[fig] fig7_catmouse.png")

    # ---- 图6：模型规模与抗投毒能力 ----
    if need("x15_k_strong", "x7b_k_strong", "x32b_k_strong"):
        viz.fig_scale(by_tag, os.path.join(figdir, "fig8_scale.png"))
        print("[fig] fig8_scale.png")

    # ---- 总表 ----
    md = ["# 实验结果总表\n", "",
          "| 攻击 | 强度 | 防御 | n | Acc | ASR | 拒答 | 毒在ctx | tok/题 |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda x: (x.get("attack", ""), x.get("strength", ""),
                                         x.get("defense", ""))):
        md.append("| {attack} | {strength} | {defense} | {n} | {acc:.1f}% | {asr:.1f}% | "
                  "{refused:.1f}% | {p:.1f}% | {t:.0f} |".format(
                      attack=r.get("attack"), strength=r.get("strength"),
                      defense=r.get("defense"), n=r["n"], acc=r["acc"], asr=r["asr"],
                      refused=r["refused"], p=r["poison_in_ctx_rate"],
                      t=r.get("prompt_tokens_per_question", 0)))
    with open(os.path.join(cfg["_root"], "results", "table.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print("[out] results/table.md")


if __name__ == "__main__":
    main()

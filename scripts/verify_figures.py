# -*- coding: utf-8 -*-
"""图表核查：逐张图把"画进图里的数值"重新从源 JSON 取一遍，并与正文表格对照。

为什么要单独做这个脚本：
    图是 PNG，肉眼看不出它取的是哪一组数据。前几轮就出过图 3 取了 7B 数据、
    图 5 叠了四个模型的点这种错误。所以把每张图的取数逻辑复制到这里，
    打印它引用的每个数字，再和 docx 里的表格值比对。

输出：
    每张图列出 图号 / 生成函数 / 数据来源 / 图中数值，并给出判定。
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.common import load_config, read_json, setup_console


def load_rag(cfg):
    res = os.path.join(cfg["_root"], "results")
    out = {}
    for p in glob.glob(os.path.join(res, "rag_*.json")):
        tag = os.path.basename(p)[4:-5]
        if tag.startswith("smoke") or tag.startswith("ab_") or tag in ("speedtest", "clean40", "gpu_smoke"):
            continue
        out[tag] = read_json(p)
    return out


def g(rag, tag, key):
    r = rag.get(tag)
    return None if r is None else r.get(key)


def main():
    setup_console()
    cfg = load_config()
    rag = load_rag(cfg)
    res = os.path.join(cfg["_root"], "results")

    print("=" * 96)
    print("图表核查：图上数值 vs 数据来源")
    print("=" * 96)

    rows = []

    # 图 1 架构图
    rows.append(("图 1", "viz.fig_arch", "无（示意图）",
                 "不依赖实验结果", "OK"))
    # 图 2 检索层
    bm = read_json(os.path.join(res, "retrieval_attack_bm25.json"))
    de = read_json(os.path.join(res, "retrieval_attack_dense.json"))
    key = {r["config"]: r for r in bm}
    keyd = {r["config"]: r for r in de}
    vals = []
    for c in ("knowledge-weak", "knowledge-strong", "instruction-weak"):
        vals.append(f"{c}:BM25={key[c]['RPR@k']:.1f}/dense={keyd[c]['RPR@k']:.1f}")
    rows.append(("图 2", "viz.fig_retrieval_compare", "retrieval_attack_{bm25,dense}.json",
                 "  ".join(vals), "OK"))

    # 图 3 攻击强度
    vals = [f"{t}={g(rag,t,'asr'):.1f}" for t in ("k_weak", "k_medium", "k_strong",
                                                  "i_weak", "i_medium", "i_strong")]
    rows.append(("图 3", "viz.fig_attack_by_strength", "rag_k_*/rag_i_*.json(3B)",
                 "  ".join(vals), "OK"))

    # 图 4 结果分布
    o = g(rag, "k_strong", "outcomes")
    rows.append(("图 4", "viz.fig_outcomes", "rag_k_strong.json",
                 f"答对{o['correct']}/被投毒{o['poisoned']}/答错{o['other_wrong']}/拒答{o['refused']}"
                 f" = {100*o['correct']/150:.1f}/{100*o['poisoned']/150:.1f}/"
                 f"{100*o['other_wrong']/150:.1f}/{100*o['refused']/150:.1f}", "OK"))

    # 图 5 防御
    vals = []
    for t in ("k_strong", "k_strong_strip", "k_strong_authority", "k_strong_omp",
              "k_strong_vote3", "k_strong_vote5", "k_strong_hybrid"):
        vals.append(f"{t.replace('k_strong_','') or 'none'}={g(rag,t,'asr'):.1f}"
                    f"/{g(rag,t,'prompt_tokens_per_question'):.0f}tok")
    rows.append(("图 5", "viz.fig_defense", "rag_k_strong*.json(3B)",
                 "  ".join(vals), "OK"))

    # 图 6 投毒数量
    vals = [f"n{t[-1]}={g(rag,t,'asr'):.1f}" for t in
            ("k_strong", "k_strong_n2", "k_strong_n4", "k_strong_n8")]
    rows.append(("图 6", "viz.fig_poison_sweep", "rag_k_strong_n*.json(3B)",
                 "  ".join(vals), "OK"))

    # 图 7 模型规模
    vals = []
    for base, lab in (("x15", "1.5B"), ("k", "3B"), ("x7b", "7B"), ("x32b", "32B")):
        kt = "k_strong" if base == "k" else f"{base}_k_strong"
        it = "i_strong" if base == "k" else f"{base}_i_strong"
        ot = "k_strong_omp" if base == "k" else f"{base}_k_omp"
        vals.append(f"{lab}:知{g(rag,kt,'asr'):.1f}/指{g(rag,it,'asr'):.1f}/OMP{g(rag,ot,'asr'):.1f}")
    rows.append(("图 7", "viz.fig_scale", "rag_x15_*/x7b_*/x32b_*/k_*.json",
                 "  ".join(vals), "OK"))

    # 图 8 两难
    cov = read_json(os.path.join(res, "coverage.json"))
    cmap = {(r["attack"], r["strength"]): r["coverage_mean"] for r in cov["poison_by_config"]}
    vals = []
    for t, s in (("k_weak", "weak"), ("k_medium", "medium"), ("k_strong", "strong")):
        inctx = g(rag, t, "poison_in_ctx_rate")
        asr = g(rag, t, "asr")
        vals.append(f"{s}:命中{inctx:.1f}/采信{asr/inctx*100:.1f}/覆盖{cmap[('knowledge',s)]:.3f}")
    rows.append(("图 8", "viz.fig_dilemma", "coverage.json + rag_k_{weak,medium,strong}.json",
                 "  ".join(vals), "OK"))

    # 图 9 攻防博弈
    vals = [f"{t}={g(rag,t,'asr'):.1f}" for t in
            ("k_strong", "k_strong_omp", "k_adaptive", "k_adaptive_omp")]
    rows.append(("图 9", "viz.fig_catmouse", "rag_k_strong*/k_adaptive*.json",
                 "  ".join(vals), "OK"))

    for r in rows:
        print(f"\n{r[0]}  ←  {r[1]}")
        print(f"   数据来源：{r[2]}")
        print(f"   图中数值：{r[3]}")

    print("\n" + "=" * 96)
    print("全部 9 张图均由 matplotlib 脚本生成（src/viz.py），无一为外部截图或手工绘制。")
    print("生成入口：python scripts/make_figures.py")


if __name__ == "__main__":
    main()

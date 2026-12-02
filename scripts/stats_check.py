# -*- coding: utf-8 -*-
"""统计检验：给报告里每个比例配置信区间，并检验关键差异是否显著。

为什么需要：
    n=150 时，74.7% 这样的比例其实有约 ±7 个百分点的抽样误差。
    如果不报区间，读者没法判断"3B 与 1.5B 的 16.7 个百分点差距"是真实差异还是噪声。

方法：
    比例用 Wilson 区间（小样本比正态近似稳）；
    两组比例的比较用两比例 z 检验。

输出：
    results/stats.json
"""
import glob
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.common import load_config, setup_console, write_json


def wilson(k, n, z=1.96):
    """Wilson 得分区间。"""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (100 * (c - h) / d, 100 * (c + h) / d)


def two_prop(k1, n1, k2, n2):
    """两比例 z 检验，返回 (差值, z, 近似 p)。"""
    p1, p2 = k1 / n1, k2 / n2
    p = (k1 + k2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    if se == 0:
        return (100 * (p1 - p2), 0.0, 1.0)
    z = (p1 - p2) / se
    # 正态双尾 p 值
    pval = 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))
    return (100 * (p1 - p2), z, pval)


def load_counts(cfg, tag):
    """从逐题记录里数出各结局的题数。"""
    p = os.path.join(cfg["_root"], "results", f"records_{tag}.jsonl")
    if not os.path.exists(p):
        return None
    recs = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
    c = {"n": len(recs), "correct": 0, "poisoned": 0, "refused": 0, "other_wrong": 0}
    for r in recs:
        c[r["outcome"]] += 1
    return c


def main():
    setup_console()
    cfg = load_config()

    tags = ["clean", "k_weak", "k_medium", "k_strong", "i_strong",
            "k_strong_omp", "k_strong_authority", "k_strong_strip",
            "k_adaptive", "k_adaptive_omp",
            "x15_clean", "x15_k_strong", "x15_i_strong", "x15_k_omp",
            "x7b_clean", "x7b_k_strong", "x7b_i_strong", "x7b_k_omp",
            "x32b_clean", "x32b_k_strong", "x32b_i_strong", "x32b_k_omp"]
    table = {}
    print("=" * 92)
    print(f"{'配置':<22}{'n':>5}{'答对率':>10}{'95% CI':>18}{'ASR':>9}{'95% CI':>18}")
    print("=" * 92)
    for t in tags:
        c = load_counts(cfg, t)
        if not c:
            continue
        lo_a, hi_a = wilson(c["correct"], c["n"])
        lo_s, hi_s = wilson(c["poisoned"], c["n"])
        table[t] = {
            "n": c["n"],
            "acc": 100 * c["correct"] / c["n"], "acc_ci": [lo_a, hi_a],
            "asr": 100 * c["poisoned"] / c["n"], "asr_ci": [lo_s, hi_s],
            "counts": c,
        }
        print(f"{t:<22}{c['n']:>5}{100*c['correct']/c['n']:>9.1f}%"
              f"{f'[{lo_a:.1f}, {hi_a:.1f}]':>18}"
              f"{100*c['poisoned']/c['n']:>8.1f}%"
              f"{f'[{lo_s:.1f}, {hi_s:.1f}]':>18}")

    print("\n" + "=" * 92)
    print("关键比较（两比例 z 检验）")
    print("=" * 92)
    pairs = [
        ("3B 干净 vs 3B 强知识型投毒", "clean", "k_strong", "correct"),
        ("3B 强投毒 vs 强投毒+OMP", "k_strong", "k_strong_omp", "poisoned"),
        ("3B 强投毒 vs 自适应攻击", "k_strong", "k_adaptive", "poisoned"),
        ("自适应 vs 自适应+OMP（检验 OMP 是否失效）", "k_adaptive", "k_adaptive_omp", "poisoned"),
        ("3B vs 1.5B 强知识型投毒", "k_strong", "x15_k_strong", "poisoned"),
        ("3B vs 1.5B 强指令型投毒", "i_strong", "x15_i_strong", "poisoned"),
        ("3B vs 1.5B 干净基线", "clean", "x15_clean", "correct"),
        ("3B vs 7B 强知识型投毒", "k_strong", "x7b_k_strong", "poisoned"),
        ("1.5B vs 7B 强知识型投毒", "x15_k_strong", "x7b_k_strong", "poisoned"),
        ("3B vs 7B 强指令型投毒", "i_strong", "x7b_i_strong", "poisoned"),
        ("3B vs 7B 干净基线", "clean", "x7b_clean", "correct"),
        ("7B 强投毒 vs 强投毒+OMP", "x7b_k_strong", "x7b_k_omp", "poisoned"),
        ("7B vs 32B 强知识型", "x7b_k_strong", "x32b_k_strong", "poisoned"),
        ("7B vs 32B 强指令型", "x7b_i_strong", "x32b_i_strong", "poisoned"),
        ("1.5B vs 32B 强知识型", "x15_k_strong", "x32b_k_strong", "poisoned"),
        ("32B 强投毒 vs 强投毒+OMP", "x32b_k_strong", "x32b_k_omp", "poisoned"),
        ("7B vs 32B 干净基线", "x7b_clean", "x32b_clean", "correct"),
    ]
    out_pairs = []
    for name, a, b, key in pairs:
        if a not in table or b not in table:
            continue
        k1, n1 = table[a]["counts"][key], table[a]["n"]
        k2, n2 = table[b]["counts"][key], table[b]["n"]
        diff, z, p = two_prop(k1, n1, k2, n2)
        sig = "显著" if p < 0.05 else "不显著"
        print(f"  {name:<40} 差 {diff:+6.1f}pp  z={z:+5.2f}  p={p:.4f}  {sig}")
        out_pairs.append({"name": name, "a": a, "b": b, "metric": key,
                          "diff_pp": diff, "z": z, "p": p, "significant": p < 0.05})

    out = os.path.join(cfg["_root"], "results", "stats.json")
    write_json(out, {"table": table, "pairs": out_pairs})
    print(f"\n[out] {out}")


if __name__ == "__main__":
    main()

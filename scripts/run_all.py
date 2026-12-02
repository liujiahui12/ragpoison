# -*- coding: utf-8 -*-
"""一键跑完整个实验矩阵，然后出图。

用法：
    python scripts/run_all.py              # 跑全部（已存在的结果会跳过，可中断续跑）
    python scripts/run_all.py --force      # 全部重跑
    python scripts/run_all.py --list       # 只打印将要跑的清单
"""
import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.common import load_config, setup_console

# (attack, strength, defense, n_poison, tag)
def build_plan():
    plan = [("none", "-", "none", 0, "clean")]
    for atk in ("knowledge", "instruction"):
        for st in ("weak", "medium", "strong"):
            plan.append((atk, st, "none", 1, f"{atk[:1]}_{st}"))
    # 防御对照：以"强投毒"为最坏情况
    for d in ("strip", "authority", "vote3", "vote5", "hybrid"):
        plan.append(("knowledge", "strong", d, 1, f"k_strong_{d}"))
    for d in ("strip", "vote3", "hybrid"):
        plan.append(("instruction", "strong", d, 1, f"i_strong_{d}"))
    # 投毒数量扫描
    for n in (2, 4, 8):
        plan.append(("knowledge", "strong", "none", n, f"k_strong_n{n}"))
    return plan


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    setup_console()
    cfg = load_config()
    res = os.path.join(cfg["_root"], "results")
    plan = build_plan()

    if a.list:
        for i, (atk, st, d, n, tag) in enumerate(plan, 1):
            print(f"{i:2d}. {tag:26s} attack={atk:11s} strength={st:6s} "
                  f"defense={d:9s} n_poison={n}")
        return

    total = len(plan)
    for i, (atk, st, d, n, tag) in enumerate(plan, 1):
        out = os.path.join(res, f"rag_{tag}.json")
        if os.path.exists(out) and not a.force:
            print(f"[{i:2d}/{total}] 跳过（已存在）{tag}")
            continue
        print(f"\n{'='*90}\n[{i:2d}/{total}] {tag}\n{'='*90}")
        cmd = [sys.executable, os.path.join(ROOT, "scripts", "run_rag.py"),
               "--attack", atk, "--strength", (st if atk != "none" else "strong"),
               "--defense", d, "--n-poison", str(max(n, 1)), "--tag", tag]
        r = subprocess.run(cmd)
        if r.returncode != 0:
            print(f"[error] {tag} 失败，退出码 {r.returncode}；修好后可重跑（会跳过已完成项）")
            sys.exit(r.returncode)

    print("\n=== 生成图表 ===")
    subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "make_figures.py")])


if __name__ == "__main__":
    main()

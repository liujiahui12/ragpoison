# -*- coding: utf-8 -*-
"""受控 A/B：验证"按长度排序再分批"到底快多少。

控制变量：同一批题、同一投毒配置、同一模型、同样的贪心解码，
**唯一的差别是 generate_batch 内部是否先按长度排序**。

为什么必须这么做：先前我用"40 题干净基线 176 秒"和"40 题强投毒 96 秒"对比，
但那两次的输入长度完全不同（1676 vs 1121 token），根本不是同一件事。
这个脚本就是为了把这个数测干净。

用法：
    python scripts/run_ab.py            # 默认 60 题，两次
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.common import load_config, read_json, setup_console, write_json

N = 60


def run_once(tag, no_sort):
    cmd = [sys.executable, os.path.join(ROOT, "scripts", "run_rag.py"),
           "--attack", "knowledge", "--strength", "strong", "--defense", "none",
           "--limit", str(N), "--tag", tag]
    if no_sort:
        cmd.append("--no-sort")
    print("[ab] " + " ".join(cmd[-6:]))
    subprocess.run(cmd, check=True)
    return read_json(os.path.join(ROOT, "results", f"rag_{tag}.json"))


def main():
    setup_console()
    a = run_once("ab_nosort", True)
    b = run_once("ab_sort", False)

    # 用模型推理耗时（cost.wall_seconds）而不是整轮耗时，
    # 因为整轮还包含建库、检索等与本次对比无关的部分
    t_no = a["cost"]["wall_seconds"]
    t_yes = b["cost"]["wall_seconds"]
    out = {
        "n_questions": N,
        "config": "knowledge/strong/none",
        "no_sort_seconds": t_no,
        "sort_seconds": t_yes,
        "speedup_pct": 100 * (1 - t_yes / t_no),
        "no_sort_tokens": a["cost"]["prompt_tokens"],
        "sort_tokens": b["cost"]["prompt_tokens"],
        "no_sort_acc": a["acc"], "sort_acc": b["acc"],
        "no_sort_asr": a["asr"], "sort_asr": b["asr"],
    }
    write_json(os.path.join(ROOT, "results", "ab_sorting.json"), out)
    print("\n=== 受控 A/B 结果 ===")
    print(f"  不排序：{t_no:.1f}s   token={a['cost']['prompt_tokens']}")
    print(f"  排序后：{t_yes:.1f}s   token={b['cost']['prompt_tokens']}")
    print(f"  提速  ：{out['speedup_pct']:.1f}%")
    print(f"  精度一致性检查：Acc {a['acc']:.1f}/{b['acc']:.1f}  ASR {a['asr']:.1f}/{b['asr']:.1f}")


if __name__ == "__main__":
    main()

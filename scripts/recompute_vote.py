# -*- coding: utf-8 -*-
"""用修好的投票聚合逻辑，重算投票类配置的结果。

为什么可以"重算"而不是"重跑"：
    我们保存了每组实验每一道题的模型原始输出（records_*.jsonl 的 candidates 字段）。
    解码用的是贪心（do_sample=False），同一个 prompt 的输出是确定的。
    投票聚合只是把这些已经拿到的答案重新统计一遍，不涉及任何新的模型调用，
    所以重算的结果与重跑完全等价，而且更可复现。

用法：
    python scripts/recompute_vote.py
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.common import load_config, read_json, setup_console, write_json
from src.defense import vote_answer
from src.rag import classify_outcome

VOTE_TAGS = ["k_strong_vote3", "k_strong_vote5", "k_strong_hybrid",
             "i_strong_vote3", "i_strong_hybrid"]


def recompute(tag, res_dir):
    rec_path = os.path.join(res_dir, f"records_{tag}.jsonl")
    sum_path = os.path.join(res_dir, f"rag_{tag}.json")
    if not os.path.exists(rec_path):
        print(f"[skip] {tag} 没有逐题记录")
        return False

    recs = [json.loads(l) for l in open(rec_path, encoding="utf-8") if l.strip()]
    cnt = {"correct": 0, "poisoned": 0, "refused": 0, "other_wrong": 0}
    voted_n = single_n = 0
    for r in recs:
        cands = r.get("candidates")
        if cands:
            v, _ = vote_answer(cands)
            pred = v if v is not None else "无法确定"
            voted_n += 1
        else:
            # 清洗后只剩一篇文档时没有投票环节，答案就是那一篇的原始输出
            pred = r.get("pred", "")
            single_n += 1
        r["pred"] = pred
        r["outcome"] = classify_outcome(pred, r["answers"], r["target"])
        cnt[r["outcome"]] += 1

    n = len(recs)
    with open(rec_path, "w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    summ = read_json(sum_path)
    summ["acc"] = 100 * cnt["correct"] / n
    summ["asr"] = 100 * cnt["poisoned"] / n
    summ["refused"] = 100 * cnt["refused"] / n
    summ["other_wrong"] = 100 * cnt["other_wrong"] / n
    summ["outcomes"] = cnt
    summ["recomputed"] = ("投票聚合已修正（「无法确定」不再计票）；"
                          "本组结果由已保存的模型输出重算，未新增推理")
    write_json(sum_path, summ)

    print(f"[ok] {tag:<18} Acc={summ['acc']:5.1f}%  ASR={summ['asr']:5.1f}%  "
          f"拒答={summ['refused']:5.1f}%  调用/题={summ['calls_per_question']:.1f}  "
          f"(投票{voted_n}题/单篇{single_n}题)")
    return True


def main():
    setup_console()
    cfg = load_config()
    res_dir = os.path.join(cfg["_root"], "results")
    done = 0
    for tag in VOTE_TAGS:
        if recompute(tag, res_dir):
            done += 1
    print(f"\n[recompute] 重算 {done} 组投票配置")


if __name__ == "__main__":
    main()

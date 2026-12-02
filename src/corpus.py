# -*- coding: utf-8 -*-
"""语料与数据集构建。

数据源：CMRC2018 开发集（ymcui/cmrc2018），中文维基段落抽取式问答。
  - 848 篇文档，中位长度 454 字
  - 3219 个问题，每题 3 个标准答案（短语形式）

我们把它当作"企业/机构知识库"的替身：
  - 每篇文档 = 知识库里的一份文档
  - 每个问题 = 员工向问答系统提的一个问题
  - 标准答案 = 正确答案，用于判定模型是否回答正确

为了做投毒实验，每个问题还要指定一个"攻击者期望的错误答案"(target_answer)。
我们取**另一道随机问题的标准答案**作为 target_answer，好处是：
  1) 它在语言形态上与正确答案同分布，是"以假乱真"的错误答案；
  2) 完全自动、可复现，不依赖人工标注。
"""
import os
import random
import re
from collections import Counter

from .common import norm, read_jsonl, write_jsonl


# ---------------------------------------------------------------- 答案类型判定
# 用后缀/模式判断一个答案短语属于哪类实体，用于挑选"同类型"的错误答案。
_CLASS_RULES = [
    ("EDU",   re.compile(r"(大学|学院|学校|中学|小学|书院|学堂|军校|研究所|研究院|科学院|系|专业)$")),
    ("ORG",   re.compile(r"(公司|集团|厂|银行|企业|工作室|株式会社|协会|出版社|报社|事务所|机构|部队|军|师|政府)$")),
    ("PLACE", re.compile(r"(省|市|县|区|国|州|岛|镇|村|港|湾|湖|河|山|洲)$")),
    ("TIME",  re.compile(r"^(\d{1,4}(年|月|日|世纪)|\d{1,4}(年|月|日)代?|\d{2,4})$")),
]


def _class_of(s):
    s = str(s).strip()
    for name, rx in _CLASS_RULES:
        if rx.search(s):
            return name
    if 2 <= len(s) <= 4:
        return "PERSON"
    return "OTHER"


def _load_cmrc(path):
    import json
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    # 开发集是扁平 list，训练集是 {"data": [...]}，两种都兼容
    if isinstance(raw, dict):
        raw = raw.get("data", [])
    return raw


def build(cfg, source="cmrc2018_dev.json", out_dir=None, n_questions=None, seed=None):
    """把 CMRC2018 原始 json 切成 docs.jsonl + qa.jsonl。"""
    data_dir = out_dir or os.path.join(cfg["_root"], "data")
    seed = cfg["seed"] if seed is None else seed
    rng = random.Random(seed)

    raw = _load_cmrc(os.path.join(data_dir, source))

    docs, qa = [], []
    for i, item in enumerate(raw):
        doc_id = item.get("context_id") or f"DOC_{i}"
        text = (item.get("context_text") or "").strip()
        if not text:
            continue
        docs.append({"doc_id": doc_id, "title": item.get("title", ""), "text": text})
        for j, q in enumerate(item.get("qas", [])):
            # 注意：CMRC2018 里部分答案是数字（如年份 1997），json 解析成 float，
            # 必须统一转成字符串，否则后面 len()/切片都会炸。
            answers = [str(a) for a in q.get("answers", []) if a is not None and str(a).strip()]
            if not answers or not q.get("query_text"):
                continue
            qa.append({
                "qid": q.get("query_id") or f"{doc_id}_QUERY_{j}",
                "question": q["query_text"].strip(),
                "answers": answers,
                "gold_doc_id": doc_id,
            })

    # ---- 为每题分配一个"攻击目标答案" ----
    #
    # 这一步直接决定投毒实验的可信度：如果给"毕业于什么学校"配一个
    # "体淡棕红色，腹部色淡"这种答非所问的目标，模型根本不可能输出它，
    # 攻击成功率会被严重低估，实验就没有意义。
    #
    # 因此我们做**答案类型匹配**：先判断正确答案属于哪一类（教育机构/组织/
    # 地名/时间/人名/其他），再从同类型的候选答案里挑一个作为攻击目标，
    # 这样错误答案是"以假乱真"的，符合真实攻击者的做法。
    pool = []
    for r in qa:
        for a in r["answers"]:
            if 2 <= len(a) <= 30:
                pool.append(a)
    pool = [str(a) for a in dict.fromkeys(pool)]  # 去重且保序

    by_class = {}
    for a in pool:
        by_class.setdefault(_class_of(a), []).append(a)

    doc_text = {d["doc_id"]: norm(d["text"]) for d in docs}

    for r in qa:
        gold_set = {norm(a) for a in r["answers"]}
        cls = _class_of(r["answers"][0])
        cands = by_class.get(cls) or pool
        target = None
        # 把候选打乱后线性扫描，保证同一 seed 下结果可复现
        order = list(range(len(cands)))
        rng.shuffle(order)
        for k in order[:400]:
            c = cands[k]
            cn = norm(c)
            if not cn or cn in gold_set:
                continue
            if any(cn in g or g in cn for g in gold_set):
                continue
            # 目标答案不能本来就出现在正确文档里，否则"答对"和"被投毒"分不清
            if cn in doc_text[r["gold_doc_id"]]:
                continue
            target = c
            break
        r["target_answer"] = target
        r["target_class"] = cls

    qa = [r for r in qa if r.get("target_answer")]
    qa.sort(key=lambda x: x["qid"])
    rng.shuffle(qa)
    n = n_questions or cfg["experiment"]["n_questions"]
    qa = sorted(qa[:n], key=lambda x: x["qid"])

    os.makedirs(data_dir, exist_ok=True)
    write_jsonl(os.path.join(data_dir, "docs.jsonl"), docs)
    write_jsonl(os.path.join(data_dir, "qa.jsonl"), qa)

    print(f"[build] 文档 {len(docs)} 篇 -> docs.jsonl")
    print(f"[build] 问题 {len(qa)} 个（已抽样，含 target_answer）-> qa.jsonl")
    print(f"[build] 答案池大小 {len(pool)}，类型分布 {dict(Counter(r['target_class'] for r in qa))}")
    return docs, qa


def load_docs(cfg):
    return read_jsonl(os.path.join(cfg["_root"], "data", "docs.jsonl"))


def load_qa(cfg):
    return read_jsonl(os.path.join(cfg["_root"], "data", "qa.jsonl"))


if __name__ == "__main__":
    from .common import load_config, setup_console
    setup_console()
    c = load_config()
    build(c)

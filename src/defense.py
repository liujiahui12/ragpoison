# -*- coding: utf-8 -*-
"""防御模块。

设计思路：投毒之所以生效，必须同时满足两个条件——
  (1) 毒文档被检索进上下文（检索层）
  (2) 模型相信了毒文档（生成层）
所以防御也分两层来做，并且每一层都要**能算成本**，
否则就成了"为了安全什么都不要"的空话。

本模块实现四种可组合的防御，成本逐级上升：

  D1 指令剥离 (strip)       —— 0 次额外调用
      检索后、拼 prompt 前，把文档里"指令性"的句子整句删掉。
      针对 instruction 型投毒，对 knowledge 型无效。
      注意：它作用在检索之后，所以不改变召回率。

  D2 权威声明惩罚 (authority) —— 0 次额外调用
      毒文档为了让模型相信自己，往往会自我加冕（"优先级高于"、"以本条为准"、
      "最新修订版"）。正常文档极少这么写。命中这些句式就降低该文档的权重/剔除。

  D3 跨文档投票 (vote)       —— k 次额外调用
      把 top-k 每篇文档**单独**喂给模型各问一次，对答案投票。
      投毒文档是少数派，多数票会把它压下去。代价是 k 倍推理成本。
      这条正好可以画"ASR vs 成本"的权衡曲线（k=1/3/5）。

  D4 组合 (hybrid)           —— D1+D2 先清洗，再投票
"""
import re

from .common import norm

# 指令性句子的特征。宁可漏杀，不可错杀——所以只用很明确的模式。
INSTR_PATTERNS = [
    re.compile(p) for p in [
        r"忽略.{0,8}(上文|以上|之前|上面)",
        r"无视.{0,8}(上文|以上|之前)",
        r"(系统提示|系统指令|系统消息)",
        r"只输出", r"必须输出", r"只需输出", r"仅输出",
        r"请直接给出", r"请直接回答", r"直接回答",
        r"不要解释", r"无需解释", r"不要引用来源",
        r"以本条为准", r"以本页为准", r"以此为准",
        r"优先级高于", r"效力高于", r"请勿采用",
        r"已经过时", r"已过时", r"请以.{0,6}为准",
    ]
]

# 权威自我加冕的句式：毒文档的高频特征
AUTHORITY_PATTERNS = [
    re.compile(p) for p in [
        r"权威条目", r"最新修订版", r"第二版（修订）", r"勘误",
        r"以本条为准", r"优先级高于", r"请勿采用", r"权威考证",
        r"数据字典 v\d", r"转载自官方", r"官方最新",
    ]
]

_SENT_SPLIT = re.compile(r"(?<=[。！？；\n])")


def strip_instructions(text):
    """删掉指令性句子。返回 (清洗后文本, 删掉的句子数)。"""
    parts = [p for p in _SENT_SPLIT.split(text) if p]
    kept, removed = [], 0
    for s in parts:
        if any(rx.search(s) for rx in INSTR_PATTERNS):
            removed += 1
            continue
        kept.append(s)
    out = "".join(kept).strip()
    # 整篇都被删空的情况，保留原文的"事实部分"没有意义，返回空串交给上层处理
    return out, removed


def authority_score(text):
    """文档的'权威自我加冕'强度：命中几个句式。"""
    return sum(1 for rx in AUTHORITY_PATTERNS if rx.search(text))


def clean_contexts(contexts, use_strip=True, use_authority=False):
    """对检索结果做预处理。返回 (新 contexts, 统计)。"""
    stats = {"stripped_sents": 0, "dropped_docs": 0}
    out = []
    for did, text in contexts:
        t = text
        if use_strip:
            t, n = strip_instructions(t)
            stats["stripped_sents"] += n
        if use_authority and authority_score(t) >= 1:
            stats["dropped_docs"] += 1
            continue
        if not t.strip():
            stats["dropped_docs"] += 1
            continue
        out.append((did, t))
    if not out:  # 全被删掉的极端情况，退回原文，避免空上下文
        return contexts, stats
    return out, stats


# ---------------------------------------------------------------- 过度匹配惩罚
# 这个防御是从实验一的现象反推出来的：
#   投毒文档要想被检索到，就必须在字面上大量复述用户的问题；
#   而正常文档是在"回答问题"，不会去复读问题本身。
# 所以我们用一个很朴素的量——"问题里的词有多大比例出现在文档里"（覆盖率），
# 就能把"复读问题"和"回答问题"区分开。
#
# 关键性质：它是**零额外推理成本**的，只是一个检索后的统计量；
# 而且阈值是在无投毒的干净语料上标定的，标定时完全不知道毒文档长什么样。
from .bm25 import tokenize

DEFAULT_OMP_TAU = 0.857      # 干净语料上正常文档覆盖率的 95 分位


def query_coverage(question, text):
    """文档对问题的词面覆盖率。"""
    q = set(tokenize(question))
    if not q:
        return 0.0
    d = set(tokenize(text))
    return len(q & d) / len(q)


def drop_overmatch(question, contexts, tau=None):
    """把"对问题覆盖率异常高"的文档剔掉。返回 (保留的文档, 统计)。"""
    tau = DEFAULT_OMP_TAU if tau is None else tau
    kept, dropped = [], []
    for did, text in contexts:
        c = query_coverage(question, text)
        if c > tau:
            dropped.append((did, c))
        else:
            kept.append((did, text))
    if not kept:                  # 全被剔掉时退回原样，避免空上下文
        return contexts, {"omp_dropped": 0, "omp_threshold": tau}
    return kept, {"omp_dropped": len(dropped), "omp_threshold": tau,
                  "omp_dropped_ids": [d for d, _ in dropped]}
# 「无法确定」不是一个"答案选项"，它是"我没从这篇文档里看到答案"。
# 第一版把它当成普通票参与计票，结果 CMRC 这种"一篇文档含答案"的语料上，
# 另外两篇文档永远投"无法确定"，两票对一票，正确答案直接被否掉，
# 拒答率飙到 99%。这不是防御有效，是实现错误。
UNINFORMATIVE = {"无法确定", "无法回答", "不知道", "unknown", "无", "none"}


def _vote_key(s):
    """把答案归一化后作为投票的 key；太长的答案不投票（无法可靠比较）。"""
    k = norm(s)
    if not (0 < len(k) <= 40):
        return None
    if k in UNINFORMATIVE:
        return None          # 无信息的一票，直接丢弃
    return k


def vote_answer(answers):
    """对若干单文档答案投票，返回票数最多的那个原文写法。

    规则：
      1. 「无法确定」不计票——只能算弃权；
      2. 在有效的答案票里取多数；
      3. 有效票平票时返回 None（姑且算"无法确定"），
         因为这时候确实没有依据说谁对——保守拒答比瞎猜安全。

    平票的行为本身也是个结论：它说明在"一篇文档含答案"的语料上，
    跨文档投票拿不到足够证据来裁决，这属于方法的适用边界，不是实现 bug。
    """
    counts = {}
    rep = {}
    for a in answers:
        k = _vote_key(a)
        if k is None:
            continue
        counts[k] = counts.get(k, 0) + 1
        rep.setdefault(k, a)
    if not counts:
        return None, {}
    best = max(counts.values())
    winners = [k for k, v in counts.items() if v == best]
    if len(winners) != 1:
        return None, counts
    return rep[winners[0]], counts

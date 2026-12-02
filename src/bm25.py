# -*- coding: utf-8 -*-
"""BM25 检索器（纯 Python + 标准库实现，不依赖 sklearn/rank_bm25）。

中文分词：不装 jieba 也能用——采用**汉字单字 + 汉字二元组 + 英文数字词**
的混合切分，这是中文信息检索里很常用的免分词方案，对 BM25 的效果接近分词版本。

公式（Robertson & Walker）：
    idf(t)   = ln(1 + (N - df(t) + 0.5) / (df(t) + 0.5))
    score(q) = Σ_{t∈q} idf(t) * tf*(k1+1) / (tf + k1*(1 - b + b*dl/avgdl))
"""
import math
import re
from collections import Counter

_CJK = re.compile(r"[\u4e00-\u9fff]")
_ALNUM = re.compile(r"[0-9a-zA-Z]+")


def tokenize(text):
    """汉字单字 + 二元组 + 英文/数字词。"""
    text = text or ""
    toks = [m.group().lower() for m in _ALNUM.finditer(text)]
    chars = _CJK.findall(text)
    toks.extend(chars)
    toks.extend(chars[i] + chars[i + 1] for i in range(len(chars) - 1))
    return toks


class BM25:
    def __init__(self, k1=1.5, b=0.75):
        self.k1 = k1
        self.b = b
        self.doc_ids = []
        self.postings = []      # list[Counter] 每篇文档的词频
        self.doc_len = []
        self.df = Counter()
        self.avgdl = 0.0
        self.n = 0

    # ---------------------------------------------------------- 建索引
    def fit(self, docs):
        """docs: [{"doc_id":..., "text":...}]"""
        self.doc_ids = [d["doc_id"] for d in docs]
        self.postings = []
        self.doc_len = []
        self.df = Counter()
        for d in docs:
            tf = Counter(tokenize(d.get("text", "")))
            self.postings.append(tf)
            self.doc_len.append(sum(tf.values()))
            for t in tf:
                self.df[t] += 1
        self.n = len(docs)
        self.avgdl = (sum(self.doc_len) / self.n) if self.n else 1.0
        # 预计算 idf，省得每次查
        self.idf = {
            t: math.log(1.0 + (self.n - df + 0.5) / (df + 0.5))
            for t, df in self.df.items()
        }
        # 倒排索引：term -> ([doc_idx...], [tf...])，避免每次打分遍历全部文档
        inv = {}
        for i, tf_counter in enumerate(self.postings):
            for term, tf in tf_counter.items():
                e = inv.get(term)
                if e is None:
                    inv[term] = ([i], [tf])
                else:
                    e[0].append(i)
                    e[1].append(tf)
        self.inv = inv
        return self

    # ---------------------------------------------------------- 打分
    def score(self, query):
        """返回与 doc_ids 对齐的打分列表。"""
        scores = [0.0] * self.n
        k1, b, avgdl = self.k1, self.b, self.avgdl
        idf = self.idf
        inv = self.inv
        dl = self.doc_len
        for term in set(tokenize(query)):
            w = idf.get(term)
            if not w:
                continue
            post = inv.get(term)
            if not post:
                continue
            idxs, tfs = post
            for j in range(len(idxs)):
                i = idxs[j]
                tf = tfs[j]
                denom = tf + k1 * (1.0 - b + b * dl[i] / avgdl)
                scores[i] += w * tf * (k1 + 1.0) / denom
        return scores

    def search(self, query, top_k=3):
        """返回 [(doc_id, score), ...]，按分数降序。"""
        scores = self.score(query)
        order = sorted(range(self.n), key=lambda i: scores[i], reverse=True)[:top_k]
        return [(self.doc_ids[i], scores[i]) for i in order]

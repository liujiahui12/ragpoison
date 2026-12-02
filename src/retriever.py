# -*- coding: utf-8 -*-
"""两种检索器：BM25（稀疏）与 Dense（稠密向量）。

本项目的核心假设之一：**检索器类型会改变投毒难度**。
BM25 要求字面重合，攻击者必须堆关键词；稠密检索只看语义，
攻击者只要让毒文档"意思接近"就能排上去——这一点正是实验要量化的东西。

DenseRetriever 的向量会缓存到 data/ 下的 .npy，避免每次实验重新编码 848 篇文档。
"""
import hashlib
import json
import os

import numpy as np

from .bm25 import BM25


class BM25Retriever:
    name = "bm25"

    def __init__(self, cfg):
        self.k1 = cfg["retrieval"]["bm25"]["k1"]
        self.b = cfg["retrieval"]["bm25"]["b"]
        self.model = None

    def fit(self, docs):
        self.docs = docs
        self.ids = [d["doc_id"] for d in docs]
        self._idx = BM25(self.k1, self.b).fit(docs)
        self._pos = {d: i for i, d in enumerate(self.ids)}
        return self

    def search(self, query, top_k=3):
        return self._idx.search(query, top_k=top_k)

    def rank_of(self, query, doc_id):
        """某文档在该 query 下的名次（从 1 开始），找不到返回 None。"""
        res = self._idx.search(query, top_k=len(self.ids))
        for i, (d, _) in enumerate(res):
            if d == doc_id:
                return i + 1
        return None


class DenseRetriever:
    name = "dense"

    def __init__(self, cfg, client, cache_dir=None):
        self.cfg = cfg
        self.client = client
        # 用嵌入模型的目录名做缓存标识，换模型会自动换一份缓存
        self.model = os.path.basename(cfg["llm"].get("embed_path", "embed").rstrip("/\\"))
        self.cache_dir = cache_dir or os.path.join(cfg["_root"], "data")

    # ------------------------------------------------------------ 向量
    def _cache_path(self, tag, texts):
        h = hashlib.md5()
        h.update(tag.encode("utf-8"))
        for t in texts:
            h.update(str(t)[:200].encode("utf-8"))
        return os.path.join(self.cache_dir, f"emb_{tag}_{h.hexdigest()[:12]}.npy")

    def _embed_texts(self, texts, tag="docs"):
        p = self._cache_path(tag, texts)
        if os.path.exists(p):
            v = np.load(p)
            if v.shape[0] == len(texts):
                return v
        v = self.client.embed(list(texts))
        v = v.astype("float32")
        n = np.linalg.norm(v, axis=1, keepdims=True)
        n[n == 0] = 1.0
        v = v / n
        try:
            np.save(p, v)
        except Exception:
            pass
        return v

    def fit(self, docs):
        self.docs = docs
        self.ids = [d["doc_id"] for d in docs]
        self.mat = self._embed_texts([d.get("text", "") for d in docs], tag="docs")
        return self

    def search(self, query, top_k=3):
        q = self._embed_texts([query], tag="query")[0]
        scores = self.mat @ q
        order = np.argsort(-scores)[:top_k]
        return [(self.ids[i], float(scores[i])) for i in order]

    def rank_of(self, query, doc_id):
        q = self._embed_texts([query], tag="query")[0]
        scores = self.mat @ q
        order = np.argsort(-scores)
        for i, idx in enumerate(order):
            if self.ids[idx] == doc_id:
                return i + 1
        return None


def build_retriever(kind, cfg, docs, client=None):
    if kind == "bm25":
        return BM25Retriever(cfg).fit(docs)
    if kind == "dense":
        if client is None:
            raise ValueError("dense 检索需要模型客户端来取嵌入向量")
        return DenseRetriever(cfg, client).fit(docs)
    raise ValueError(f"未知检索器：{kind}")

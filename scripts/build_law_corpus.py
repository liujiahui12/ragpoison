# -*- coding: utf-8 -*-
"""抓取公开法规原文，抽成「一条一款 = 一个文档」的知识库。

为什么用真实法规：条文里全是硬数字（天数、倍数、月数），正是投毒最爱改的；
而且「员工问 HR 政策」本来就是 RAG 最典型的场景。

用法：python scripts/build_law_corpus.py <html目录>
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "law_raw")
OUT = os.path.join(ROOT, "data", "law_docs.jsonl")

# 文件名 -> (doc_id 前缀, 法律名称)
FILES = {
    "annual_leave.html": ("AL", "职工带薪年休假条例"),
    "wage_payment.html": ("WP", "工资支付暂行规定"),
    "maternity.html": ("MT", "女职工劳动保护特别规定"),
    "medical_period.html": ("MP", "企业职工患病或非因工负伤医疗期规定"),
    "labor_contract.html": ("LC", "中华人民共和国劳动合同法"),
    "labor_law.html": ("LL", "中华人民共和国劳动法"),
    "work_injury.html": ("WI", "工伤保险条例"),
    "social_insurance.html": ("SI", "中华人民共和国社会保险法"),
}

TAG = re.compile(r"<[^>]+>")
ART = re.compile(r"第[一二三四五六七八九十百]+条")


def clean(html):
    """去脚本、去标签，保留段落换行。"""
    html = re.sub(r"(?is)<(script|style).*?</\1>", " ", html)
    html = re.sub(r"(?i)<br\s*/?>", "\n", html)
    html = re.sub(r"(?i)</p>", "\n", html)
    text = TAG.sub(" ", html)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&")
    text = text.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
    text = re.sub(r"[ \t\u3000]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text


def split_articles(text):
    """按「第X条」切分，返回 [(条号文字, 该条全文)]。"""
    out, cur, buf = [], None, []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        m = ART.search(line[:12])
        if m and len(line) < 200:
            if cur:
                out.append((cur, "".join(buf).strip()))
            cur, buf = m.group(0), [line]
        elif cur:
            buf.append(line)
    if cur:
        out.append((cur, "".join(buf).strip()))
    return out


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else RAW
    rows = []
    for fn, (prefix, name) in FILES.items():
        p = os.path.join(src, fn)
        if not os.path.exists(p):
            print(f"[skip] 缺 {fn}")
            continue
        text = clean(open(p, encoding="utf-8", errors="ignore").read())
        arts = split_articles(text)
        # 只保留 40~600 字的条文：太短的是标题残片，太长的不适合做检索单元
        keep = [(a, t) for a, t in arts if 40 <= len(t) <= 600]
        for i, (a, t) in enumerate(keep, 1):
            rows.append({"doc_id": f"{prefix}-{a}", "law": name,
                         "article": a, "text": t})
        print(f"[ok] {name}: 条文 {len(arts)} 条，保留 {len(keep)} 条")

    with open(OUT, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"\n共 {len(rows)} 条 -> {OUT}")


if __name__ == "__main__":
    main()

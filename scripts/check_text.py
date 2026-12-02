# -*- coding: utf-8 -*-
"""报告文字规范检查（对应评分表里"排版+文字规范"那 10 分）。

检查项：
  1. 中文里混入半角标点（逗号、句号、问号、感叹号、分号、冒号）
  2. 连续重复的标点
  3. 中文之间的多余空格
  4. 括号、中文引号是否成对
  5. 数字与中文之间的半角括号（如 "（150 题）" 是合规的，这里只报不配对）
  6. 常见错别字/易混词粗查（如 "的的" "了了" "进行进行"）

用法：
    python scripts/check_text.py
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from docx import Document

sys.stdout.reconfigure(encoding="utf-8")

CJK = r"[\u4e00-\u9fff]"
HALF_PUNCT = re.compile(rf"{CJK}[,;:?!](?={CJK})")
DOUBLE_PUNCT = re.compile(r"[，。；：！？、]{2,}")
CJK_SPACE = re.compile(rf"{CJK}\s+{CJK}")
DUP_CHAR = re.compile(r"(的的|了了|是是|在在|和和|这这|就就|不不)")


def check(paras, label):
    issues = []
    for i, t in enumerate(paras):
        if not t.strip():
            continue
        for name, rx in [("中文里混入半角标点", HALF_PUNCT),
                         ("连续重复标点", DOUBLE_PUNCT),
                         ("中文之间多余空格", CJK_SPACE),
                         ("疑似重复字", DUP_CHAR)]:
            for m in rx.finditer(t):
                s = max(0, m.start() - 12)
                issues.append((name, label, i, t[s:m.end() + 12]))
        # 括号配对
        if t.count("（") != t.count("）"):
            issues.append(("全角括号不配对", label, i, t[:40]))
        if t.count("「") != t.count("」"):
            issues.append(("中文引号不配对", label, i, t[:40]))
    return issues


def main():
    path = os.path.join(os.path.dirname(ROOT), "《信息安全A1》大作业报告.docx")
    if not os.path.exists(path):
        print(f"[fatal] 找不到 {path}")
        sys.exit(2)
    doc = Document(path)

    texts = [p.text for p in doc.paragraphs]
    for tb in doc.tables:
        for row in tb.rows:
            for c in row.cells:
                texts.append(c.text)

    issues = check(texts, "正文")
    if not issues:
        print("[PASS] 未发现标点/空格/配对类问题")
        return
    print(f"发现 {len(issues)} 处，按类型汇总：")
    from collections import Counter
    print(Counter(i[0] for i in issues))
    print()
    for name, _lbl, _i, ctx in issues[:40]:
        print(f"  [{name}] …{ctx}…")


if __name__ == "__main__":
    main()

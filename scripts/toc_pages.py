# -*- coding: utf-8 -*-
"""从导出的 PDF 里反查每个标题的页码，写出 results/toc_pages.json。

背景：本报告改用**静态目录**（Word 的 TOC 域会让这个文档打开卡死，
原因未查明）。静态目录要页码，而页码只有排版后才知道，
所以流程是两遍：
    第一遍  build_report.py 生成无页码目录的 docx + headings.json
            finalize_docx.py 导出 PDF
    本脚本  从 PDF 里找每个标题出现在第几页
    第二遍  build_report.py 填页码重生成 → finalize_docx.py 再导出

因为两遍的目录行数完全相同，分页不会变，所以页码可以直接复用。

用法：
    python scripts/toc_pages.py <pdf路径>
"""
import json
import os
import re
import sys

import pymupdf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")


def norm(s):
    """去掉所有空白，便于在 PDF 文本里匹配（PDF 里的空格常常不一致）。"""
    return re.sub(r"\s+", "", s)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    pdf = sys.argv[1] if len(sys.argv) > 1 else \
        os.path.join(os.path.dirname(ROOT), "《信息安全A1》大作业报告.pdf")
    heads = json.load(open(os.path.join(RES, "headings.json"), encoding="utf-8"))
    doc = pymupdf.open(pdf)
    print(f"[toc] PDF 共 {len(doc)} 页，标题 {len(heads)} 个")

    # 目录页里也印着所有标题，直接全篇搜索会把页码全定位到目录上。
    # 目录页的可识别特征是**大量点前导符**（"……"），正文页一个都没有。
    toc_idx = [i for i in range(len(doc))
               if len(re.findall(r"\.{3,}", doc[i].get_text())) >= 3]
    start = (max(toc_idx) + 1) if toc_idx else 0
    print(f"[toc] 目录占第 {[i + 1 for i in toc_idx]} 页，正文从第 {start + 1} 页开始搜索")

    pages = {}
    missing = []
    for h in heads:
        key = norm(h["text"])
        found = None
        for i in range(start, len(doc)):
            if key and key in norm(doc[i].get_text()):
                found = i + 1
                break
        if found:
            pages[h["text"]] = found
        else:
            missing.append(h["text"])

    with open(os.path.join(RES, "toc_pages.json"), "w", encoding="utf-8") as f:
        json.dump(pages, f, ensure_ascii=False, indent=2)

    for h in heads:
        print(f"  {h['text'][:44]:<48} -> {pages.get(h['text'], '未找到')}")
    if missing:
        print(f"\n[!] 有 {len(missing)} 个标题没在 PDF 里定位到：{missing}")
    print(f"[out] {os.path.join(RES, 'toc_pages.json')}")


if __name__ == "__main__":
    main()

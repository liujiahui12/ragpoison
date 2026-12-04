# -*- coding: utf-8 -*-
"""给第 4、5 章补章首引言。

这两章是唯一「H1 下面直接接 H2」的，其他章都有引言段。
补一句既让结构一致，也把上一章的结论接到本章的问题上，避免读者觉得跳。
"""
import sys

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt

SRC = r"E:\信息安全大作业\《信息安全A1》大作业报告1.docx"

INTROS = [
    ("4.1  实验一：毒文档能否挤进检索结果",
     "这一章把攻击拆成四条线分别量：毒文档能不能被检索到、模型会不会被带偏、"
     "四种防御值不值得用、以及投多少篇才够。每条线都在同一批 150 题上跑，便于横向比较。"),
    ("5.1  把攻击拆成两段",
     "第四章把强度、防御、投毒数量和模型规模四条线各自量了一遍，但没回答一个问题："
     "一次投毒究竟卡在哪一环。这一章把它拆成两段来看，再由此讨论攻防双方各自的取舍。"),
]


def body_format(p):
    pf = p.paragraph_format
    pf.first_line_indent = Pt(24)
    pf.line_spacing = 1.5
    pf.space_after = Pt(6)
    for r in p.runs:
        r.font.size = Pt(12)
        r.font.name = "Times New Roman"
        rpr = r._element.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        if rf is None:
            from docx.oxml import OxmlElement
            rf = OxmlElement("w:rFonts")
            rpr.append(rf)
        rf.set(qn("w:eastAsia"), "宋体")


def main():
    d = Document(SRC)
    added = 0
    for anchor_text, text in INTROS:
        target = None
        for p in d.paragraphs:
            if p.style.name.startswith("Heading") and p.text.strip() == anchor_text:
                target = p
                break
        if target is None:
            print(f"[miss] 找不到标题 {anchor_text}")
            continue
        # 已存在就跳过
        prev = target._p.getprevious()
        if prev is not None and text[:8] in "".join(prev.itertext()):
            print(f"[skip] {anchor_text} 前已有引言")
            continue
        new_p = target.insert_paragraph_before()
        run = new_p.add_run(text)
        body_format(new_p)
        added += 1
        print(f"[ok] 已给 {anchor_text[:12]} 加引言")
    d.save(SRC)
    print(f"共新增 {added} 段")
    return 0


if __name__ == "__main__":
    sys.exit(main())

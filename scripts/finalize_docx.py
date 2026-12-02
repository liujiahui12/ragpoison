# -*- coding: utf-8 -*-
"""用 Word 打开报告、更新域（目录、页码），再导出 PDF。

为什么要走 Word：
    python-docx 生成的是静态文件，目录那一段只是"域"，没被计算过，
    直接交上去会是空的或者显示占位文字。用 Word 打开一次并 UpdateFields，
    目录和页码才会真正填好。这是提交前必须做的一步。

用法：
    python scripts/finalize_docx.py
"""
import os
import sys

import win32com.client as win32

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# build_report.py 会把"实际保存成功的那个文件"写进这里，
# 因为目标文件可能被 Word 或预览进程占用而临时换了版本号
_TXT = os.path.join(ROOT, "results", "report_target.txt")
if os.path.exists(_TXT):
    DOCX = open(_TXT, encoding="utf-8").read().strip()
else:
    DOCX = os.path.join(os.path.dirname(ROOT), "《信息安全A1》大作业报告.docx")
PDF = DOCX[:-5] + ".pdf"


def main():
    if not os.path.exists(DOCX):
        print(f"[fatal] 找不到 {DOCX}")
        sys.exit(2)
    word = win32.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        doc = word.Documents.Open(DOCX, ReadOnly=False)
        # 更新所有域：目录、交叉引用、页码
        doc.Fields.Update()
        for i in range(1, doc.TablesOfContents.Count + 1):
            doc.TablesOfContents(i).Update()
        doc.Repaginate()
        doc.Save()
        doc.ExportAsFixedFormat(PDF, 17)   # 17 = wdExportFormatPDF
        pages = doc.ComputeStatistics(2)   # 2 = wdStatisticPages
        words = doc.ComputeStatistics(0)   # 0 = wdStatisticWords
        chars = doc.ComputeStatistics(3)   # 3 = wdStatisticCharacters
        doc.Close(SaveChanges=False)
        print(f"[final] 页数 {pages}，字数 {words}，字符数(不计空格) {chars}")
        print(f"[final] 已保存 docx 并导出 {PDF}")
    finally:
        word.Quit()


if __name__ == "__main__":
    main()

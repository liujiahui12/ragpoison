# -*- coding: utf-8 -*-
"""检查报告规范性：每张图表是否都在正文中被引述、编号是否连续。

学术写作的硬性要求是"图表必须在正文里被提到"，否则读者不知道作者
为什么放它。这个脚本把这件事自动化，避免靠肉眼漏看。

用法：
    python scripts/check_refs.py
"""
import os
import re
import sys

from docx import Document

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TXT = os.path.join(ROOT, "results", "report_target.txt")
DOCX = open(_TXT, encoding="utf-8").read().strip() if os.path.exists(_TXT) else \
    os.path.join(os.path.dirname(ROOT), "《信息安全A1》大作业报告.docx")

CAP = re.compile(r"^(图|表)\s*([A-Z]?-?\d+)\s")


def main():
    doc = Document(DOCX)
    caps = []           # (kind, num, text)
    body = []           # 非题注、非目录的正文
    for p in doc.paragraphs:
        t = p.text.strip()
        if not t:
            continue
        if p.style.name.startswith("toc"):
            continue
        m = CAP.match(t)
        if m:
            caps.append((m.group(1), m.group(2), t))
        else:
            body.append(t)
    text = "\n".join(body)

    print(f"共发现 {len(caps)} 个图表题注\n")
    missing = []
    for kind, num, cap in caps:
        # 允许 "图 6" / "表 6" / "图 3、图 4" 等写法
        pat = re.compile(rf"{kind}\s*{re.escape(num)}(?!\d)")
        n = len(pat.findall(text))
        flag = "" if n else "  ← 正文未引用"
        if not n:
            missing.append((kind, num, cap))
        print(f"  {cap[:46]:<48} 正文引用 {n} 次{flag}")

    # 编号连续性
    print()
    for kind in ("图", "表"):
        nums = [c[1] for c in caps if c[0] == kind and c[1].isdigit()]
        nums = [int(x) for x in nums]
        nums.sort()
        expect = list(range(1, len(nums) + 1))
        if nums != expect:
            print(f"[!] {kind} 编号不连续：实际 {nums}，期望 {expect}")
        else:
            print(f"[ok] {kind} 编号 1..{len(nums)} 连续")

    print()
    if missing:
        print(f"[FAIL] 有 {len(missing)} 个图表未被正文引用：")
        for k, n, c in missing:
            print(f"    {c[:50]}")
        sys.exit(1)
    print("[PASS] 所有图表均在正文中被引用")


if __name__ == "__main__":
    main()

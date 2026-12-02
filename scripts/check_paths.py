# -*- coding: utf-8 -*-
"""检查代码里是否写死了本机的绝对路径（上传 GitHub 前必须清掉）。

判据：出现 "盘符:\\" 形式的字面量，且不是 URL。
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PAT = re.compile(r"[A-Za-z]:\\")
URL = re.compile(r"https?://")


def main():
    hits = 0
    for d in ("src", "scripts"):
        base = os.path.join(ROOT, d)
        if not os.path.isdir(base):
            continue
        for f in sorted(os.listdir(base)):
            if not f.endswith(".py"):
                continue
            p = os.path.join(base, f)
            for i, line in enumerate(open(p, encoding="utf-8"), 1):
                if PAT.search(line) and not URL.search(line):
                    print(f"{d}/{f}:{i}: {line.strip()[:100]}")
                    hits += 1
    print(f"\n写死绝对路径的行数：{hits}")
    return 0 if hits == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

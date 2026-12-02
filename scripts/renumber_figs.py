# -*- coding: utf-8 -*-
"""把新插入的架构图定为图 1，原有图 1..8 顺延为 2..9。

做法：对 report_content.py 里的 "图 N" 做**降序**替换（N=8→1），
这样不会出现"图 2 变成图 3 又被二次替换成图 4"的问题。
题注和正文引用用的是同一种写法，所以一次替换两处都对。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "report_content.py")


def main():
    s = io.open(P, encoding="utf-8").read()
    if "图 9" in s and "图 1  系统总体架构" in s:
        print("[skip] 已经顺延过")
        return
    for n in range(8, 0, -1):
        old, new = f"图 {n}", f"图 {n + 1}"
        c = s.count(old)
        if c:
            # 用负向断言避免把 "图 1" 误配到 "图 12"
            s = re.sub(re.escape(old) + r"(?!\d)", new, s)
            print(f"  {old} -> {new}  ({c} 处)")
    io.open(P, "w", encoding="utf-8").write(s)
    print("完成")


if __name__ == "__main__":
    main()

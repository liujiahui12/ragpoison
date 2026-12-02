# -*- coding: utf-8 -*-
"""把"夹在中文之间的 ASCII 引号"批量换成中文引号「」。

用法：
    python scripts/fix_quotes.py <文件路径>

原理：全局扫描"前后都是中文"的 " ，按出现顺序交替替换成 「 和 」。
中文引号成对出现，全局计数因此能正确配对（跨行的引号也处理得了）。
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

CJK = r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]"
PAT = re.compile(f"(?<={CJK})\"(?={CJK})")


def fix(path):
    src = io.open(path, encoding="utf-8").read()
    n = {"i": 0}

    def rep(m):
        ch = "「" if n["i"] % 2 == 0 else "」"
        n["i"] += 1
        return ch

    out = PAT.sub(rep, src)
    io.open(path, "w", encoding="utf-8").write(out)
    print(f"[fix] 替换 {n['i']} 处 -> {path}")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        fix(p)

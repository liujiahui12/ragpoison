# -*- coding: utf-8 -*-
"""扫描 Python 源文件里"夹在中文之间的 ASCII 引号"。

问题的来源：正文里的引号本该用中文全角引号，但手工输入时容易打成 ASCII 的 "，
它会把 Python 字符串提前截断，报 "unterminated string literal"。
这个脚本一次性把所有可疑位置列出来，避免一轮一轮试错。

判据：某个 " 的前一个字符是汉字/中文标点，且后一个字符也是汉字/中文标点，
      那它几乎不可能是字符串定界符（定界符外侧一般是 ( , = 空白 或行首）。
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

CJK = r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]"
PAT = re.compile(f"(?<={CJK})\"(?={CJK})")


def main(paths):
    total = 0
    for p in paths:
        lines = io.open(p, encoding="utf-8").read().split("\n")
        for i, line in enumerate(lines, 1):
            if PAT.search(line):
                total += 1
                print(f"{p}:{i}")
                print(f"    {line.strip()[:100]}")
    print(f"\n合计可疑行 {total} 行")


if __name__ == "__main__":
    main(sys.argv[1:])

# -*- coding: utf-8 -*-
"""补充图表引述句（第二轮）。

第一轮只改到了"已有句子"的地方；通读后发现 4.2 / 4.3 / 4.4 三节是
标题后直接接表格，中间完全没有承上启下的说明。这在写作规范上是不合格的：
读者看到一张表却不知道作者为什么放它。

这里按"在 add_table/add_figure 之前插入一行 body(...)"的方式补，
锚点是那些唯一的 cap= 字符串，所以可重复运行。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "report_content.py")

# (锚点行里的唯一片段, 插在它前面的引导句)
INSERTS = [
    ('cap="表 1  威胁模型的基本假设"',
     '    body(doc, "本作品采用的威胁模型如表 1 所示。")\n'),
    ('cap="表 2  处理流程与防御的对应关系"',
     '    body(doc, "流水线各环节的处理内容与对应防御如表 2 所示。")\n'),
    ('cap="表 4  不同攻击配置下的问答表现（150 题）"',
     '    body(doc, "用同一批题跑六种攻击配置，结果如表 4 与图 2 所示。")\n'),
    ('add_figure(doc, F("fig4_outcomes.png")',
     '    body(doc, "把强知识型投毒那组的回答按四类拆开，结果如图 3 所示。")\n'),
    ('cap="表 5  各防御的效果与成本（强投毒，150 题）"',
     '    body(doc, "以最坏情况（强知识型）为基准测各防御，效果与成本如表 5 与图 4 所示。")\n'),
    ('cap="表 9  OMP 的效果（含与 D2 的对比）"',
     '    body(doc, "OMP 与已有防御的对比见表 9，覆盖率、命中率与采信率的关系见图 7。")\n'),
    ('cap="表 11  企业制度知识库的应用案例（8 个问题）"',
     '    body(doc, "逐题的修复效果如表 11 所示。")\n'),
    ('fig5_poison_sweep.png',
     '    body(doc, "把每题毒文档数量从 1 提到 8，攻击成功率的变化如图 5 所示。")\n'),
]


def main():
    lines = io.open(P, encoding="utf-8").read().split("\n")
    out = []
    added = 0
    for ln in lines:
        hit = None
        for anchor, ins in INSERTS:
            if anchor in ln:
                hit = (anchor, ins)
                break
        if hit:
            # 防止重复插入
            prev = "\n".join(out[-3:])
            if hit[1].strip() not in prev:
                out.append(hit[1].rstrip("\n"))
                added += 1
                print(f"[ok  ] {hit[0][:40]}… 前插引述句")
        out.append(ln)
    io.open(P, "w", encoding="utf-8").write("\n".join(out))
    print(f"\n插入 {added} 处引述句")


if __name__ == "__main__":
    main()

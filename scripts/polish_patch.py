# -*- coding: utf-8 -*-
"""通读后的查漏补缺：修错误 + 补两处缺失的正文解读。

发现的问题：
  1. 5.2 节写"第一章的检索实验"，但检索实验在 4.1 节，第一章是作品概述；
  2. 4.2 节的图 4（结果分布）放上去之后没有任何解读，读者不知道它想说明什么；
  3. 表 5 里有 D4 组合的数据，但 4.3 节只讲了 D1/D2/D3，漏掉了 D4；
  4. 4.5 节说"唯一一个推翻预期的结果"，但 5.4 节的自适应攻击同样推翻了预期；
  5. 个人总结里句号后多一个空格。
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "report_content.py")

PAIRS = [
    # 1. 章节引用错误
    ('body(doc, "既然瓶颈在采信，就要找什么样的文档更容易被采信。第一章的检索实验留下一个未被利用的细节："',
     'body(doc, "既然瓶颈在采信，就要找什么样的文档更容易被采信。4.1 节的检索实验留下一个未被利用的细节："'),
    # 4. "唯一"改成更准确的说法
    ('"**这是本作品唯一一个推翻自己预期的结果。**")',
     '"**这是本作品里最出乎意料的一个结果。**")'),
    # 5. 多余空格
    ("快了 27%。 这种问题", "快了 27%。这种问题"),
]

# 2. 图 4 之后补解读（插在 add_figure(fig4_outcomes) 之后）
ADD_AFTER_FIG4 = '''    add_figure(doc, F("fig4_outcomes.png"), "图 4  强知识型投毒下的回答结果分布", width_cm=12.5)
    body(doc, "图 4 里还有一项值得单独说：**答错但非目标**占了 8.7%。这说明模型并非每次都照着假答案复述，"
              "有时它是被三篇互相矛盾的材料搅乱，自己编了一个答案。从攻防角度看这算部分成功——"
              "攻击者未必需要用户看到某个特定答案，让系统不可信本身就已经达到目的。"
              "这也解释了为什么单纯用「答案是否等于攻击目标」来衡量攻击，会低估实际的破坏力。")'''

# 3. D3 段之后补 D4 解读（插在 4.3 节 D3 那段之后）
ADD_AFTER_D3 = '''    body(doc, f"D4 组合把三件事叠在一起：先用权威惩罚剔除毒文档，再对剩下的文档投票。"
              f"答对率 {fmt(rag,'k_strong_hybrid','acc')}、攻击成功率 {fmt(rag,'k_strong_hybrid','asr')}、"
              f"拒答率 {fmt(rag,'k_strong_hybrid','refused')}，每题 "
              f"{rag['k_strong_hybrid']['calls_per_question']:.1f} 次调用、"
              f"{rag['k_strong_hybrid']['prompt_tokens_per_question']:.0f} token。"
              "不过它的收益大半来自第一步——清洗之后有 70 道题只剩一篇文档，根本用不着投票；"
              "真正走投票的 80 题里剩下的都是干净文档，投票自然一致。"
              "换句话说，组合防御的上限主要由 D2 决定，而 D2 是可以被规避的。"
              "这也提醒一件事：评估防御时不能只看聚合指标，得看清楚是谁在起作用。")'''

OLD_FIG4 = '    add_figure(doc, F("fig4_outcomes.png"), "图 4  强知识型投毒下的回答结果分布", width_cm=12.5)'
OLD_D3_TAIL = '"这是字符串级投票在中文短答上的固有局限，补到五票也没解决（ASR 仅从 3.3% 降到 1.3%，token 却涨到 2275）。")'


def main():
    s = io.open(P, encoding="utf-8").read()
    hit = miss = 0

    for a, b in PAIRS:
        if a in s:
            s = s.replace(a, b)
            hit += 1
        else:
            miss += 1
            print(f"[miss] {a[:40]}…")

    if OLD_FIG4 in s and "答错但非目标**占了 8.7%" not in s:
        s = s.replace(OLD_FIG4, ADD_AFTER_FIG4)
        hit += 1
        print("[ok  ] 图 4 之后补解读")
    else:
        print("[skip] 图 4 解读已存在或锚点缺失")

    if OLD_D3_TAIL in s and "D4 组合把三件事叠在一起" not in s:
        s = s.replace(OLD_D3_TAIL, OLD_D3_TAIL + "\n" + ADD_AFTER_D3)
        hit += 1
        print("[ok  ] D3 之后补 D4 解读")
    else:
        print("[skip] D4 解读已存在或锚点缺失")

    io.open(P, "w", encoding="utf-8").write(s)
    print(f"\n完成：改动 {hit} 处，未命中 {miss} 处")


if __name__ == "__main__":
    main()

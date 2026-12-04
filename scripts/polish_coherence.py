# -*- coding: utf-8 -*-
"""连贯性与冗余修订：只动措辞和段落顺序，不改数据。

1) 5.3 把「0.0% 的代价」段落移到强攻击效果之后（现在它排在中档段后面，
   读者会误以为在说中档——中档是 22.7%，没有 0.0%）
2) 5.3 中档段删掉与上一段重复的结论，只留数据和一句限定
3) 5.3 阈值段把「标定值」插到括号里，读着顺一点
4) 5.5 同一段里「同一攻击模板族内」出现两次，去掉开头那次
5) 7.4 推理栈的解释与 8 章重复，7.4 收成一句指向第 8 章
6) 7.2 「可分解框架」改成「分层诊断口径」（它是条件概率恒等式，不算框架）
"""
import sys

from docx import Document

SRC = r"E:\信息安全大作业\《信息安全A1》大作业报告1.docx"


def set_text(p, text):
    if not p.runs:
        p.add_run("")
    p.runs[0].text = text
    for r in p.runs[1:]:
        r.text = ""


def find(ps, prefix):
    for p in ps:
        if p.text.strip().startswith(prefix):
            return p
    return None


def main():
    d = Document(SRC)
    ps = list(d.paragraphs)

    # ---- 1) 调整 5.3 段落顺序：代价段移到「但它不是万能的」之前
    cost = find(ps, "但 0.0% 的代价要拆开看")
    limit = find(ps, "但它不是万能的")
    if cost is not None and limit is not None:
        limit._p.addprevious(cost._p)
        print("[1] 已把‘代价’段移到强攻击效果之后")

    # ---- 2) 中档段去掉重复结论
    mid = find(ps, "补测中档攻击")
    if mid is not None:
        set_text(mid,
                 "补测中档攻击：毒文档覆盖率均值 0.730，只有 22% 越过 τ。OMP 把 ASR 从 31.3% "
                 "压到 22.7%，答对率 47.3% 到 48.7%，但拒答率从 7.3% 升到 16.7%。"
                 "与强攻击下 74.7% 降到 0.0% 相比，这一档只拦下约三成——拦截率基本等于覆盖率越过 τ 的比例。")
        print("[2] 中档段已去重")

    # ---- 3) 阈值段措辞
    tau = find(ps, "阈值 τ 不是随手定的")
    if tau is not None:
        set_text(tau,
                 "阈值 τ 不是随手定的，所以单独做了敏感性分析：把 τ 设为 0.75、0.857（标定值）、0.95 "
                 "各跑一遍，攻击成功率依次为 0.7%、0.0%、0.0%，答对率依次为 47.3%、68.0%、76.7%。")
        print("[3] 阈值段措辞已顺")

    # ---- 4) 5.5 去掉重复限定
    duo = find(ps, "这个两难不是人为构造的")
    if duo is not None:
        t = duo.text
        t2 = t.replace("而是在同一攻击模板族内两组单调关系撞在一起的结果：",
                       "而是两组单调关系撞在一起的结果：")
        if t2 != t:
            set_text(duo, t2)
            print("[4] 5.5 去掉重复的‘同一模板族内’")

    # ---- 5) 7.4 推理栈说明收短
    scale = find(ps, "第四，规模不提供单调的安全增益")
    if scale is not None:
        t = scale.text
        old = ("还要强调：7B 与 32B 走云端接口，量化方式与服务端版本不可控，四档并非同栈对照。"
               "因此这一条只作“在本实验的混合推理栈下观察到非单调”的观察，"
               "不宣称规模本身导致更易被投毒；“换个更大的模型就安全”仍是需要警惕的误解，但证据只是间接的。")
        new = ("需要说明的是，7B 与 32B 走云端接口，四档并非同栈对照，"
               "因此这一条只作“在混合推理栈下观察到非单调”的观察，具体限制见第 8 章；"
               "“换个更大的模型就安全”仍是需要警惕的误解，但本作品的证据只是间接的。")
        if old in t:
            set_text(scale, t.replace(old, new))
            print("[5] 7.4 已收短，与第 8 章不再重复")

    # ---- 6) 7.2 措辞
    diag = find(ps, "第二，给出 ASR 的可分解框架")
    if diag is not None:
        t = diag.text
        t2 = t.replace("第二，给出 ASR 的可分解框架，并用它定位真正的瓶颈。",
                       "第二，给出 ASR 的分层诊断口径，并用它定位真正的瓶颈。")
        if t2 != t:
            set_text(diag, t2)
            print("[6] 7.2 措辞改为‘分层诊断口径’")

    d.save(SRC)
    print("已保存")
    return 0


if __name__ == "__main__":
    sys.exit(main())

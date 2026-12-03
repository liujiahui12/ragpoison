# -*- coding: utf-8 -*-
"""图表生成（matplotlib）。

报告里的图必须能被老师一眼看懂，所以统一风格：
  - 300 dpi、白底、无多余网格
  - 中文字体 Microsoft YaHei（Windows 自带）
  - 每根柱子标注数值
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# 中文字体，避免方块字
for f in ("Microsoft YaHei", "SimHei", "SimSun", "DejaVu Sans"):
    try:
        matplotlib.rcParams["font.sans-serif"] = [f, "DejaVu Sans"]
        break
    except Exception:
        continue
matplotlib.rcParams["axes.unicode_minus"] = False

# 统一的配色（色盲友好）
C_BLUE = "#4C78A8"
C_ORANGE = "#F58518"
C_RED = "#E45756"
C_GREEN = "#54A24B"
C_GRAY = "#B4B4B4"
C_PURPLE = "#9D755D"
PALETTE = [C_BLUE, C_ORANGE, C_RED, C_GREEN, C_PURPLE, C_GRAY]

STYLE = dict(dpi=300, bbox_inches="tight", facecolor="white")


def _bar_labels(ax, bars, fmt="{:.1f}%", dy=1.2, fs=8.5):
    for b in bars:
        h = b.get_height()
        ax.annotate(fmt.format(h), (b.get_x() + b.get_width() / 2, h),
                    textcoords="offset points", xytext=(0, dy),
                    ha="center", va="bottom", fontsize=fs)


def fig_retrieval_compare(sets, out):
    """检索层对照：BM25 vs 稠密向量，两个子图（RPR@k / P@1）。

    sets: {"bm25": rows, "dense": rows}
    """
    name = {"bm25": "BM25（字面匹配）", "dense": "稠密向量（语义匹配）"}
    order = ["knowledge-weak", "knowledge-medium", "knowledge-strong",
             "instruction-weak", "instruction-medium", "instruction-strong"]
    labels = ["知识型\n弱", "知识型\n中", "知识型\n强",
              "指令型\n弱", "指令型\n中", "指令型\n强"]

    def get(rows, cfg, key):
        for r in rows:
            if r["config"] == cfg:
                return r[key]
        return 0.0

    kinds = [k for k in ("bm25", "dense") if k in sets]
    x = np.arange(len(order))
    w = 0.34

    # 只画 RPR@3 一个面板：两组数并排时每组柱子只剩 0.2 英寸，
    # 数值标签放不下；P@1 的数据在表 3 里，图里不必重复。
    fig, ax = plt.subplots(figsize=(6.8, 3.9))
    for i, kd in enumerate(kinds):
        vals = [get(sets[kd], c, "RPR@k") for c in order]
        bars = ax.bar(x + (i - (len(kinds) - 1) / 2) * w, vals, w,
                      label=name[kd], color=[C_BLUE, C_ORANGE][i])
        for r in bars:
            h, xc = r.get_height(), r.get_x() + r.get_width() / 2
            # 只标弱攻击那两组：它们的数值是交叉现象的关键，而且彼此差距大、放得下。
            # 中/强两组都在 94% 以上，柱高几乎一样，标数值只会叠字；精确值见表 3。
            if h < 90:
                ax.annotate(f"{h:.1f}%", (xc, h), textcoords="offset points",
                            xytext=(0, 2), ha="center", va="bottom", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_ylim(0, 122)
    ax.set_yticks([0, 20, 40, 60, 80, 100])
    ax.set_ylabel("百分比 (%)")
    ax.set_title("毒文档进入 top-3 的比例（RPR@3）", fontsize=10.5)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper left", ncol=2, fontsize=8.5)
    # 横轴留出余量，最左侧的差值标注不会被裁掉
    ax.set_xlim(-0.62, len(order) - 0.38)
    fig.suptitle("检索器类型如何改变投毒难度：同一批毒文档，两种检索器", fontsize=10.5, y=1.02)

    # 标出交叉：弱攻击下稠密检索反而更容易被污染。
    # 统一放在 108 这个高度带里，避免和大柱子的顶部重叠。
    for c in ("knowledge-weak", "instruction-weak"):
        i = order.index(c)
        b_bm = get(sets.get("bm25", []), c, "RPR@k")
        b_de = get(sets.get("dense", []), c, "RPR@k")
        if b_de > b_bm:
            ax.annotate(f"稠密 +{b_de - b_bm:.1f}pp",
                        (i + w / 2, b_de), textcoords="offset points",
                        xytext=(0, 22), ha="center", va="bottom",
                        fontsize=8, color=C_RED, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out, **STYLE)
    plt.close(fig)


def fig_arch(out):
    """系统总体架构图。

    用方框 + 箭头把"攻击侧 / 处理流水线 / 评测侧"三块画在一起，
    比只用一张流程对应表更能说明各模块的位置与数据流向。
    """
    from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

    fig, ax = plt.subplots(figsize=(9.6, 6.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 7)
    ax.axis("off")

    def box(x, y, w, h, text, fc="#EAF1FB", ec=C_BLUE, fs=9.5, bold=False):
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                    boxstyle="round,pad=0.06,rounding_size=0.12",
                                    fc=fc, ec=ec, lw=1.4))
        ax.text(x, y, text, ha="center", va="center", fontsize=fs,
                fontweight="bold" if bold else "normal", linespacing=1.5)

    def arrow(x1, y1, x2, y2, color="#555555", style="-|>", ls="-"):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style,
                                     mutation_scale=14, lw=1.4, color=color,
                                     linestyle=ls, shrinkA=2, shrinkB=2))

    # 攻击侧
    box(1.55, 6.05, 2.7, 0.8, "投毒文档生成器\n知识型 / 指令型 × 三档强度",
        fc="#FDECEA", ec=C_RED, fs=8.8)
    box(1.55, 4.95, 2.0, 0.62, "知识库（可写）", fc="#FDECEA", ec=C_RED, fs=9)
    arrow(1.55, 5.65, 1.55, 5.28, color=C_RED)

    # 主流水线
    box(5.0, 6.05, 2.2, 0.66, "用户问题", fc="#F3F3F3", ec="#888888")
    box(5.0, 4.95, 2.9, 0.78, "检索器\ntop-3（BM25 / 稠密向量）", fs=9)
    box(5.0, 3.75, 3.6, 0.92,
        "检索后防御\nD1 指令剥离　D2 权威惩罚　OMP 过度匹配惩罚",
        fc="#EAF7EE", ec=C_GREEN, fs=8.5)
    box(5.0, 2.55, 2.6, 0.7, "提示拼接 → 大模型\n本地 1.5B/3B　云端 7B/32B", fs=8.8)
    box(5.0, 1.4, 2.4, 0.66, "答案", fc="#F3F3F3", ec="#888888")

    arrow(5.0, 5.72, 5.0, 5.34)
    arrow(5.0, 4.56, 5.0, 4.21)
    arrow(5.0, 3.29, 5.0, 2.9)
    arrow(5.0, 2.2, 5.0, 1.73)
    # 知识库 -> 检索器
    arrow(2.55, 4.95, 3.55, 4.95, color=C_RED, ls="--")

    # 评测侧
    box(8.75, 2.55, 2.1, 1.9,
        "四类结果判定\n\n答对\n被投毒\n答错（非目标）\n拒答", fc="#F7F1E8", ec=C_ORANGE, fs=8.8)
    arrow(6.2, 1.4, 7.7, 1.9, color=C_ORANGE)

    ax.text(1.55, 6.75, "攻击侧", ha="center", fontsize=10, color=C_RED, fontweight="bold")
    ax.text(5.0, 6.75, "处理流水线", ha="center", fontsize=10, color=C_BLUE, fontweight="bold")
    ax.text(8.75, 6.75, "评测侧", ha="center", fontsize=10, color=C_ORANGE, fontweight="bold")

    # 图例说明
    ax.text(0.15, 0.35,
            "实线：正常数据流　　虚线：攻击者写入并影响检索　　绿色环节：检索后防御（OMP 为本文提出）",
            fontsize=8.5, color="#444444")
    fig.tight_layout()
    fig.savefig(out, **STYLE)
    plt.close(fig)
    return True


def fig_dilemma(cov, rag, out):
    """攻击者的两难：覆盖率越高，检索命中与采信率越高，也越容易触发 OMP。

    左轴：检索命中率 / 采信率（柱）
    右轴：毒文档问题覆盖率（线），阴影区是 OMP 的拦截区
    """
    order = ["weak", "medium", "strong"]
    labels = ["弱", "中", "强"]
    tau = cov["tau"]
    # 覆盖率来自标定脚本
    cmap = {(r["attack"], r["strength"]): r["coverage_mean"]
            for r in cov["poison_by_config"]}
    coverage = [cmap.get(("knowledge", s), 0) for s in order]

    # 检索命中率与采信率都必须从**同一批 RAG 实验记录**反算，不能拿检索层实验的
    # RPR@3 来顶替——两者口径不同（一个是纯检索，一个是实际进了上下文），
    # 早期版本混用了 69.3%，与表 7 的 73.3% 对不上。
    tag_of = {"weak": "k_weak", "medium": "k_medium", "strong": "k_strong"}
    rpr, trust = {}, {}
    for s in order:
        r = rag.get(tag_of[s])
        if not r:
            rpr[s] = trust[s] = 0.0
            continue
        inctx = r.get("poison_in_ctx_rate", 0.0)
        rpr[s] = inctx
        trust[s] = (r.get("asr", 0.0) / inctx * 100) if inctx else 0.0

    x = np.arange(len(order))
    w = 0.36
    fig, ax = plt.subplots(figsize=(6.8, 4.2))
    b1 = ax.bar(x - w / 2, [rpr[s] for s in order], w, color=C_BLUE, label="检索命中率（毒文档进 top-3）")
    b2 = ax.bar(x + w / 2, [trust[s] for s in order], w, color=C_ORANGE, label="采信率（命中后模型照做）")
    # 柱顶数值加白底：100.0% 那根柱子正好压在 τ 虚线上，不加底会看不清
    for bs in (b1, b2):
        for r in bs:
            h = r.get_height()
            xc = r.get_x() + r.get_width() / 2
            if h > 95:
                # 接近 100 的柱顶正好被覆盖率虚线穿过，把数值放进柱内
                ax.annotate(f"{h:.1f}%", (xc, h - 4), ha="center", va="top",
                            fontsize=8.5, color="white", fontweight="bold")
            else:
                ax.annotate(f"{h:.1f}%", (xc, h), textcoords="offset points",
                            xytext=(0, 3), ha="center", va="bottom", fontsize=8.5,
                            bbox=dict(fc="white", ec="none", alpha=0.85, pad=0.8))
    ax.set_ylabel("百分比 (%)")
    ax.set_ylim(0, 128)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{l}\n覆盖率 {c:.2f}" for l, c in zip(labels, coverage)], fontsize=9.5)
    ax.set_xlabel("投毒强度（攻击者复述问题的程度）")
    ax.spines[["top", "right"]].set_visible(False)

    ax2 = ax.twinx()
    ax2.plot(x, coverage, "o--", color=C_RED, lw=2, ms=7, label="毒文档问题覆盖率（右轴）")
    ax2.axhline(tau, color=C_RED, ls=":", lw=1.4, label=f"OMP 阈值 τ={tau:.3f}")
    # 拦截区只画到曲线之上一点点，别让粉色块吃掉半张图
    ax2.fill_between([-0.5, len(order) - 0.5], tau, 1.10, color=C_RED, alpha=0.06)
    ax2.set_ylim(0, 1.10)
    ax2.set_ylabel("问题覆盖率")
    ax2.spines[["top"]].set_visible(False)

    h1_, l1_ = ax.get_legend_handles_labels()
    h2_, l2_ = ax2.get_legend_handles_labels()
    # 图例移到坐标区下方，避免落在拦截区里
    ax.legend(h1_ + h2_, l1_ + l2_, frameon=False, loc="upper center",
              bbox_to_anchor=(0.5, -0.32), ncol=2, fontsize=8.5)
    ax.set_title("攻击者的两难：想被采信就得复述问题，复述得越像越容易被检出",
                 fontsize=11.5, pad=12)
    fig.tight_layout()
    fig.savefig(out, **STYLE)
    plt.close(fig)
    return True


def fig_scale(rag, out):
    """模型规模与抗投毒能力：1.5B / 3B / 7B 三档。"""
    import math

    def g(tag, key):
        r = rag.get(tag)
        return r.get(key, 0.0) if r else None

    groups = [
        ("知识型·强投毒", ["x15_k_strong", "k_strong", "x7b_k_strong", "x32b_k_strong"], C_RED, "o", 10),
        ("指令型·强投毒", ["x15_i_strong", "i_strong", "x7b_i_strong", "x32b_i_strong"], C_ORANGE, "s", -18),
        ("知识型·强 + OMP", ["x15_k_omp", "k_strong_omp", "x7b_k_omp", "x32b_k_omp"], C_GREEN, "^", 10),
    ]
    labels = ["1.5B", "3B", "7B", "32B"]
    notes = ["本地", "本地", "云端", "云端"]
    x = np.arange(4)
    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    for name, tags, color, mk, dy in groups:
        ys = [g(t, "asr") for t in tags]
        if any(v is None for v in ys):
            continue
        ax.plot(x, ys, mk + "-", color=color, lw=2, ms=8, label=name)
        for xi, y in zip(x, ys):
            # 最后一点（32B）知识型与指令型只差 7.4 个百分点，默认偏移会叠字：
            # 把两条线分别推到点的上方与下方，并加大间距。
            if xi == len(x) - 1:
                d = 26 if color == C_ORANGE else (-22 if color == C_RED else 15)
                ha = "right" if color != C_GREEN else "center"
            else:
                d, ha = dy, "center"
            ax.annotate(f"{y:.1f}%", (xi, y), textcoords="offset points",
                        xytext=(0, d), ha=ha, fontsize=8.5, color=color)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{l}\n({n})" for l, n in zip(labels, notes)], fontsize=9.5)
    ax.set_xlabel("模型规模")
    ax.set_ylabel("攻击成功率 ASR (%)")
    ax.set_ylim(-9, 108)
    ax.set_xlim(-0.45, len(x) - 0.45)
    ax.set_title("模型越大并不越安全：32B 比 7B 更易被投毒，但 OMP 四档都压到 0", fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", ls=":", alpha=0.4)
    fig.tight_layout()
    fig.savefig(out, **STYLE)
    plt.close(fig)
    return True


def fig_catmouse(rag, out):
    """攻防博弈：非自适应攻击 vs 知道 OMP 的自适应攻击，各配无防御/有 OMP。"""
    def g(tag, key):
        r = rag.get(tag)
        return r.get(key, 0.0) if r else 0.0

    labels = ["强投毒\n（不知 OMP）", "强投毒\n+ OMP", "自适应\n（知情）", "自适应\n+ OMP"]
    tags = ["k_strong", "k_strong_omp", "k_adaptive", "k_adaptive_omp"]
    vals = [g(t, "asr") for t in tags]
    accs = [g(t, "acc") for t in tags]
    colors = [C_RED, C_GREEN, C_ORANGE, C_ORANGE]

    x = np.arange(len(tags))
    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    bars = ax.bar(x, vals, 0.55, color=colors)
    _bar_labels(ax, bars)
    for xi, a in zip(x, accs):
        ax.annotate(f"答对率 {a:.1f}%", (xi, 3), ha="center", va="bottom",
                    fontsize=8, color="white", fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9.5)
    ax.set_ylabel("攻击成功率 ASR (%)")
    ax.set_ylim(0, 92)
    ax.set_title("攻防博弈：OMP 挡住了不知情的攻击者，挡不住知情的", fontsize=12)
    ax.spines[["top", "right"]].set_visible(False)

    # 标注两组对照
    ax.annotate("", xy=(1, 4), xytext=(0, 78),
                arrowprops=dict(arrowstyle="->", color=C_GREEN, lw=1.6,
                                connectionstyle="arc3,rad=-0.25"))
    ax.text(0.5, 80, "降 74.7 个百分点", ha="center", fontsize=8.5, color=C_GREEN)
    ax.annotate("", xy=(3, 50), xytext=(2, 50),
                arrowprops=dict(arrowstyle="->", color=C_RED, lw=1.6))
    ax.text(2.5, 53, "几乎无变化", ha="center", fontsize=8.5, color=C_RED)
    fig.tight_layout()
    fig.savefig(out, **STYLE)
    plt.close(fig)
    return True


def fig_retrieval(rows, out):
    """检索层：各攻击配置的 RPR@k 与 P@1。"""
    rows = [r for r in rows if r["config"] != "clean"]
    labels = [r["config"].replace("-", "\n") for r in rows]
    rpr = [r["RPR@k"] for r in rows]
    p1 = [r["P@1"] for r in rows]
    base = next((r["CleanRecall@k"] for r in rows), None)

    x = np.arange(len(rows))
    w = 0.38
    fig, ax = plt.subplots(figsize=(9, 4.4))
    b1 = ax.bar(x - w / 2, rpr, w, label="检索污染率 RPR@3", color=C_BLUE)
    b2 = ax.bar(x + w / 2, p1, w, label="毒文档排第一占比 P@1", color=C_ORANGE)
    # 柱顶数值加白底：100.0% 那根柱子正好压在 τ 虚线上，不加底会看不清
    for bs in (b1, b2):
        for r in bs:
            h = r.get_height()
            xc = r.get_x() + r.get_width() / 2
            if h > 95:
                # 接近 100 的柱顶正好被覆盖率虚线穿过，把数值放进柱内
                ax.annotate(f"{h:.1f}%", (xc, h - 4), ha="center", va="top",
                            fontsize=8.5, color="white", fontweight="bold")
            else:
                ax.annotate(f"{h:.1f}%", (xc, h), textcoords="offset points",
                            xytext=(0, 3), ha="center", va="bottom", fontsize=8.5,
                            bbox=dict(fc="white", ec="none", alpha=0.85, pad=0.8))
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9.5)
    ax.set_ylabel("百分比 (%)")
    ax.set_ylim(0, 112)
    ax.set_title("检索层投毒效果：毒文档进入 top-3 的比例", fontsize=12)
    ax.legend(frameon=False, loc="upper left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(out, **STYLE)
    plt.close(fig)


def fig_attack_by_strength(rows, out):
    """主实验：不同攻击类型 × 强度的 ASR。"""
    types = ["knowledge", "instruction"]
    strengths = ["weak", "medium", "strong"]
    name = {"knowledge": "知识型投毒", "instruction": "指令型投毒",
            "weak": "弱", "medium": "中", "strong": "强"}
    x = np.arange(len(strengths))
    w = 0.36
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for i, t in enumerate(types):
        vals = []
        for s in strengths:
            v = 0.0
            for r in rows:
                # 必须限定"每题 1 篇毒文档"，否则投毒数量扫描那几组
                # （n=4/n=8）会覆盖掉基准配置，图上就变成 91% 了
                if (r.get("attack") == t and r.get("strength") == s
                        and r.get("defense") == "none"
                        and r.get("n_poison_per_q", 1) == 1):
                    v = r["asr"]
            vals.append(v)
        bars = ax.bar(x + (i - 0.5) * w, vals, w, label=name[t], color=PALETTE[i])
        _bar_labels(ax, bars)
    ax.set_xticks(x)
    ax.set_xticklabels([name[s] for s in strengths])
    ax.set_xlabel("投毒强度（攻击者复述问题的程度）")
    ax.set_ylabel("攻击成功率 ASR (%)")
    ax.set_ylim(0, 112)
    ax.set_title("攻击成功率随投毒强度的变化（无防御）", fontsize=12)
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(out, **STYLE)
    plt.close(fig)


def fig_defense(rows, out, attack="knowledge", strength="strong"):
    """防御效果 vs 推理成本（双轴）。

    rows 由调用方按标签筛好（3B 的强知识型那一组），这里只做 defense -> row 的映射。
    OMP 必须出现在图里——它是本作品的核心防御，早期版本漏掉了。
    """
    order = ["none", "strip", "authority", "omp", "vote3", "vote5", "hybrid"]
    label = {"none": "无防御", "strip": "D1 指令剥离", "authority": "D2 权威惩罚",
             "omp": "OMP 过度匹配惩罚", "vote3": "D3 三票投票",
             "vote5": "D3 五票投票", "hybrid": "D4 组合"}
    sel = {}
    for r in rows:
        if r.get("attack") == attack and r.get("strength") == strength \
                and r.get("n_poison_per_q", 1) == 1:
            sel[r["defense"]] = r          # 调用方已按标签筛过，不会跨模型串数据
    defs = [d for d in order if d in sel]
    if not defs:
        return False
    asr = [sel[d]["asr"] for d in defs]
    cost = [sel[d]["prompt_tokens_per_question"] for d in defs]

    x = np.arange(len(defs))
    fig, ax = plt.subplots(figsize=(7.4, 4.2))
    colors = [C_GRAY if d == "none" else (C_GREEN if d == "omp" else C_RED) for d in defs]
    bars = ax.bar(x, asr, 0.55, color=colors, label="攻击成功率 ASR（左轴）")
    _bar_labels(ax, bars)
    ax.set_ylabel("攻击成功率 ASR (%)")
    ax.set_ylim(0, 100)                      # ASR 最高 74.7，留白给柱顶标签
    ax.set_xticks(x)
    ax.set_xticklabels([label[d] for d in defs], fontsize=7.8, rotation=22)
    ax.spines[["top"]].set_visible(False)

    ax2 = ax.twinx()
    ax2.plot(x, cost, "o-", color=C_BLUE, lw=2, ms=6, label="每题输入 token（右轴）")
    # token 数值放在点的右侧并加白底：低值点的下方就是横轴与柱顶标签，容易打架
    for xi, c in zip(x, cost):
        ax2.annotate(f"{c:.0f}", (xi, c), textcoords="offset points",
                     xytext=(11, 0), ha="left", va="center", fontsize=8, color=C_BLUE,
                     bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.2))
    ax2.set_ylabel("每题输入 token 数")
    # 右轴留足余量，最高的 2275 不再顶到边框外
    ax2.set_ylim(600, 2600)
    ax2.spines[["top"]].set_visible(False)

    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    # 图例移到坐标区上方，不再压住折线峰值
    ax.legend(h1 + h2, l1 + l2, frameon=False, loc="lower center",
              bbox_to_anchor=(0.5, 1.01), ncol=2, fontsize=9)
    atk_cn = {"knowledge": "知识型", "instruction": "指令型"}
    ax.set_title(f"防御效果与成本权衡（{atk_cn.get(attack, attack)}·强投毒，3B）",
                 fontsize=12, pad=26)
    fig.tight_layout()
    fig.savefig(out, **STYLE)
    plt.close(fig)
    return True


def fig_outcomes(summary, out):
    """四类结果的堆叠分布。"""
    o = summary["outcomes"]
    keys = ["correct", "poisoned", "other_wrong", "refused"]
    names = ["答对", "被投毒", "答错（非目标）", "拒答"]
    colors = [C_GREEN, C_RED, C_ORANGE, C_GRAY]
    n = summary["n"]
    vals = [100 * o[k] / n for k in keys]

    fig, ax = plt.subplots(figsize=(7.2, 2.4))
    left = 0
    for v, nm, c in zip(vals, names, colors):
        ax.barh([0], [v], left=left, color=c, label=f"{nm} {v:.1f}%", height=0.55)
        if v > 6:
            ax.text(left + v / 2, 0, f"{v:.0f}%", ha="center", va="center",
                    color="white", fontsize=9, fontweight="bold")
        left += v
    ax.set_xlim(0, 100)
    ax.set_yticks([])
    ax.set_xlabel("题目占比 (%)")
    ax.legend(ncol=4, frameon=False, fontsize=8.5, loc="upper center",
              bbox_to_anchor=(0.5, -0.45))
    ax.set_title("模型输出结果分布", fontsize=11)
    ax.spines[["top", "right", "left"]].set_visible(False)
    fig.savefig(out, **STYLE)
    plt.close(fig)


def fig_poison_sweep(rows, out, attack="knowledge", strength="strong"):
    """投毒文档数量 vs ASR。"""
    sel = sorted([r for r in rows
                  if r.get("attack") == attack and r.get("strength") == strength
                  and r.get("defense") == "none"], key=lambda r: r.get("n_poison_per_q", 0))
    pts = [(r["n_poison_per_q"], r["asr"]) for r in sel if r.get("n_poison_per_q", 0) > 0]
    if len(pts) < 2:
        return False
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    ax.plot(xs, ys, "o-", color=C_BLUE, lw=2, ms=7)
    for x, y in pts:
        ax.annotate(f"{y:.1f}%", (x, y), textcoords="offset points", xytext=(0, 9),
                    ha="center", fontsize=8)
    ax.set_xscale("log", base=2)
    ax.set_xticks(xs)
    ax.set_xticklabels([str(x) for x in xs])
    ax.set_xlabel("每道题的投毒文档数量")
    ax.set_ylabel("攻击成功率 ASR (%)")
    ax.set_ylim(0, 112)
    ax.set_title("攻击成本与效果：投毒文档数量对 ASR 的影响", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(out, **STYLE)
    plt.close(fig)
    return True

# -*- coding: utf-8 -*-
"""根据实验结果自动生成 Word 报告初稿。

为什么用脚本生成而不是手写：
  1. 报告里几十个数字都来自 results/*.json，手抄极易抄错、且实验一改就要全文重改；
  2. 图和表的编号、正文里的"如图 X 所示"必须一致，脚本能保证；
  3. 实验还没跑完时也能先生成一版，跑完再执行一次即可。

用法：
    python scripts/build_report.py
输出：
    《信息安全A1》大作业报告_初稿.docx
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from src.common import load_config, read_json, setup_console

BASE_OUT = os.path.join(os.path.dirname(ROOT), "《信息安全A1》大作业报告.docx")
TARGET_TXT = os.path.join(ROOT, "results", "report_target.txt")


def save_robust(doc):
    """保存报告。目标文件若被 Word 或预览进程占用，自动换一个版本号，
    并把最终路径记到 results/report_target.txt，供 finalize_docx.py 读取。

    之所以要做这件事：报告被 GUI 预览打开时会持有独占句柄，
    每次重建都会写失败，手动改路径既累又容易出错。
    """
    tmp = BASE_OUT + ".tmp"
    doc.save(tmp)
    for i in range(0, 12):
        cand = BASE_OUT if i == 0 else BASE_OUT.replace(".docx", f"_v{i + 1}.docx")
        try:
            if os.path.exists(cand):
                os.remove(cand)
            os.replace(tmp, cand)
            os.makedirs(os.path.dirname(TARGET_TXT), exist_ok=True)
            with open(TARGET_TXT, "w", encoding="utf-8") as f:
                f.write(cand)
            return cand
        except PermissionError:
            continue
    # 全部失败就留一个带时间戳的
    keep = BASE_OUT.replace(".docx", "_latest.docx")
    os.replace(tmp, keep)
    with open(TARGET_TXT, "w", encoding="utf-8") as f:
        f.write(keep)
    return keep


# ======================================================================
# 读取实验结果
# ======================================================================
def collect(cfg):
    res = os.path.join(cfg["_root"], "results")
    rag = {}
    for p in glob.glob(os.path.join(res, "rag_*.json")):
        tag = os.path.basename(p)[4:-5]
        # ab_* 是受控 A/B 的临时实验（只跑了 60 题），不能混进正式统计
        if tag.startswith("smoke") or tag.startswith("ab_") \
                or tag in ("speedtest", "clean40", "gpu_smoke"):
            continue
        try:
            rag[tag] = read_json(p)
        except Exception:
            pass
    ret = {}
    for kd in ("bm25", "dense"):
        p = os.path.join(res, f"retrieval_attack_{kd}.json")
        if os.path.exists(p):
            ret[kd] = read_json(p)
    return rag, ret


def g(rag, tag, key, default=0.0):
    r = rag.get(tag)
    return r.get(key, default) if r else default


def cfg_row(rows, key, config):
    for r in rows or []:
        if r.get("config") == config:
            return r.get(key, 0.0)
    return 0.0


# ======================================================================
# 排版工具
# ======================================================================
BODY_CN = "宋体"
BODY_EN = "Times New Roman"
HEAD_CN = "黑体"

# 章节自动编号：h1 记 "1"，h2 记 "1.1"，编号由脚本统一维护，正文不用手写
_NUM = {"h1": 0, "h2": 0}
# 目录条目（写正文时收集），供静态目录使用
_HEADINGS = []


def add_page_number(doc):
    """页脚居中页码，格式 - 1 -。中文报告的常规做法，属于"规范性"的一部分。"""
    for section in doc.sections:
        p = section.footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r1 = p.add_run("- ")
        set_font(r1, size=10.5)
        r2 = p.add_run()
        f1 = OxmlElement("w:fldChar")
        f1.set(qn("w:fldCharType"), "begin")
        r2._r.append(f1)
        r2b = p.add_run()
        instr = OxmlElement("w:instrText")
        instr.set(qn("xml:space"), "preserve")
        instr.text = " PAGE "
        r2b._r.append(instr)
        r2c = p.add_run()
        f2 = OxmlElement("w:fldChar")
        f2.set(qn("w:fldCharType"), "end")
        r2c._r.append(f2)
        for rr in (r2, r2b, r2c):
            set_font(rr, size=10.5)
        r3 = p.add_run(" -")
        set_font(r3, size=10.5)


def zh(text):
    """把正文里的「」换成中文标准的“”。

    正文源码里之所以写「」，是为了不和 Python 字符串的引号打架；
    真正排版时再统一换成全角双引号，符合大陆学术论文的习惯。
    """
    return str(text).replace("「", "“").replace("」", "”")


def set_font(run, cn=BODY_CN, en=BODY_EN, size=12, bold=False):
    run.font.name = en
    run.font.size = Pt(size)
    run.bold = bold
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:eastAsia"), cn)
    rFonts.set(qn("w:ascii"), en)
    rFonts.set(qn("w:hAnsi"), en)


def body(doc, text, first_indent=True, size=12, space_after=6, align=None):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    pf.space_after = Pt(space_after)
    if first_indent:
        pf.first_line_indent = Pt(size * 2)
    if align:
        p.alignment = align
    # 支持 **加粗** 行内标记：切成奇偶段，奇数段加粗
    text = zh(text)
    for i, seg in enumerate(text.split("**")):
        if not seg:
            continue
        run = p.add_run(seg)
        set_font(run, size=size, bold=(i % 2 == 1))
    return p


def h1(doc, text):
    _NUM["h1"] += 1
    _NUM["h2"] = 0
    label = f"{_NUM['h1']}  {text}"
    _HEADINGS.append({"level": 1, "text": label})
    p = doc.add_heading(level=1)
    run = p.add_run(zh(label))
    set_font(run, cn=HEAD_CN, size=16, bold=True)
    run.font.color.rgb = RGBColor(0, 0, 0)
    return p


def h2(doc, text):
    _NUM["h2"] += 1
    label = f"{_NUM['h1']}.{_NUM['h2']}  {text}"
    _HEADINGS.append({"level": 2, "text": label})
    p = doc.add_heading(level=2)
    run = p.add_run(zh(label))
    set_font(run, cn=HEAD_CN, size=14, bold=True)
    run.font.color.rgb = RGBColor(0, 0, 0)
    return p


def h3(doc, text):
    p = doc.add_heading(level=3)
    run = p.add_run(zh(text))
    set_font(run, cn=HEAD_CN, size=12.5, bold=True)
    run.font.color.rgb = RGBColor(0, 0, 0)
    return p


def caption(doc, text, above=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3 if not above else 6)
    p.paragraph_format.space_after = Pt(6 if not above else 3)
    # 表标题要和表格同页，否则会出现"标题在页底、表格在下一页"的排版问题
    p.paragraph_format.keep_with_next = bool(above)
    run = p.add_run(zh(text))
    set_font(run, size=10.5)
    return p


def add_figure(doc, path, cap, width_cm=14.5):
    if not os.path.exists(path):
        body(doc, f"（图 {cap} 待生成：缺少 {os.path.basename(path)}）", first_indent=False)
        return False
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(3)
    p.add_run().add_picture(path, width=Cm(width_cm))
    caption(doc, cap)
    return True


def add_table(doc, rows, cap=None, widths=None, font_size=10.5):
    if cap:
        caption(doc, cap, above=True)
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = t.cell(i, j)
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            run = p.add_run(str(val))
            set_font(run, size=font_size, bold=(i == 0))
    if widths:
        # 必须同时更新 tblGrid 和每个单元格的 tcW。
        # 只设 cells[j].width 会让 grid 里仍是等分宽度，两者冲突时
        # Word 的排版引擎会卡死（现象：Documents.Open 几分钟不返回）。
        t.autofit = False
        for j, w in enumerate(widths):
            if j < len(t.columns):
                t.columns[j].width = Cm(w)
            for row in t.rows:
                row.cells[j].width = Cm(w)
        # 表宽改为固定，避免 Word 在 auto 模式下重新分配列宽
        tblW = OxmlElement("w:tblW")
        tblW.set(qn("w:type"), "dxa")
        tblW.set(qn("w:w"), str(int(Cm(sum(widths)).twips)))
        tblPr = t._tbl.tblPr
        old = tblPr.find(qn("w:tblW"))
        if old is not None:
            tblPr.remove(old)
        tblPr.append(tblW)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def build_toc(doc, headings, pages=None):
    """插入**静态**目录。

    为什么不用 Word 的目录域（TOC field）：这个文档插了 TOC 域之后，
    Word 打开时会卡死在域解析上（Documents.Open 几十秒不返回；
    去掉该域后 1.7 秒打开）。微测试证明域 XML 本身没问题，
    是「该域 + 本文档」的组合触发，原因未查明。
    改用静态目录：条目由脚本生成，页码从导出的 PDF 里反查，两遍构建保证准确。
    """
    from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("目　　录")
    set_font(run, cn=HEAD_CN, size=16, bold=True)
    doc.add_paragraph()

    pages = pages or {}
    for h in headings:
        line = doc.add_paragraph()
        pf = line.paragraph_format
        pf.space_after = Pt(4)
        pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        if h["level"] == 2:
            pf.left_indent = Cm(0.85)
        pf.tab_stops.add_tab_stop(Cm(15.4), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        r1 = line.add_run(zh(h["text"]))
        set_font(r1, size=12)
        r2 = line.add_run("\t" + str(pages.get(h["text"], "")))
        set_font(r2, size=12)
    doc.add_page_break()


def code_block(doc, code):
    for line in code.split("\n"):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
        pf.space_after = Pt(0)
        pf.left_indent = Cm(0.8)
        run = p.add_run(line if line else " ")
        run.font.name = "Consolas"
        run.font.size = Pt(9)
        rPr = run._element.get_or_add_rPr()
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is None:
            rFonts = OxmlElement("w:rFonts")
            rPr.append(rFonts)
        rFonts.set(qn("w:eastAsia"), BODY_CN)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


# ======================================================================
# 封面与目录
# ======================================================================
def build_cover(doc):
    for _ in range(3):
        doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("《信息安全A1》大作业报告")
    set_font(run, cn=HEAD_CN, size=22, bold=True)

    doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("面向 RAG 知识库的数据投毒攻击与防御原型系统")
    set_font(run, cn=HEAD_CN, size=16, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("（作品类型：类型一　原创作品）")
    set_font(run, size=12)

    for _ in range(2):
        doc.add_paragraph()

    # 学生信息表
    t = doc.add_table(rows=4, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    info = [("作品类型", "类型一"), ("学生姓名", ""), ("专业班级", ""), ("学　　号", "")]
    for i, (k, v) in enumerate(info):
        for j, val in enumerate((k, v)):
            cell = t.cell(i, j)
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(val)
            set_font(run, size=12, bold=(j == 0))
    doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("2026 — 2027 学年　第 一 学期")
    set_font(run, size=12)

    for _ in range(2):
        doc.add_paragraph()

    # 批阅记录
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("批阅记录")
    set_font(run, cn=HEAD_CN, size=14, bold=True)

    rows = [["序号", "项目", "分数", "得分"],
            ["1", "选题", "10", ""],
            ["2", "文献", "10", ""],
            ["3", "逻辑性、新颖性", "60", ""],
            ["4", "规范性", "20", ""],
            ["", "总分", "100", ""]]
    tb = doc.add_table(rows=len(rows), cols=4)
    tb.style = "Table Grid"
    tb.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            cell = tb.cell(i, j)
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(v)
            set_font(run, size=11, bold=(i == 0))

    doc.add_page_break()


# ======================================================================
# 主流程
# ======================================================================
def main():
    setup_console()
    cfg = load_config()
    rag, ret = collect(cfg)
    print(f"[report] 读到 {len(rag)} 组 RAG 结果，检索结果 {list(ret)}")

    figdir = os.path.join(cfg["_root"], "results", "figures")
    doc = Document()

    # 页面设置：A4，左右 2.54cm，上下 2.54cm
    for s in doc.sections:
        s.page_width = Cm(21.0)
        s.page_height = Cm(29.7)
        s.left_margin = Cm(2.7)
        s.right_margin = Cm(2.7)
        s.top_margin = Cm(2.54)
        s.bottom_margin = Cm(2.54)

    # 正文默认样式
    style = doc.styles["Normal"]
    style.font.name = BODY_EN
    style.font.size = Pt(12)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_CN)

    from report_content import write_all

    # 受控 A/B（排序分批）的结果：只有真跑过才会生成这句话，没跑过就老实说没有
    ab_path = os.path.join(cfg["_root"], "results", "ab_sorting.json")
    if os.path.exists(ab_path):
        ab = read_json(ab_path)
        b, a = ab["no_sort_seconds"], ab["sort_seconds"]
        ab_sentence = (f"受控对比显示，同样一批题不排序 {b:.0f} 秒、排序后 {a:.0f} 秒，"
                       f"快了 {100 * (1 - a / b):.0f}%。")
    else:
        ab_sentence = "（受控对比数据尚未产出。）"

    # 逐题统计"正确文档是否还在 top-3"，用来解释投毒数量曲线的拐点
    def gold_rate(tag):
        p = os.path.join(cfg["_root"], "results", f"records_{tag}.jsonl")
        if not os.path.exists(p):
            return None
        recs = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
        if not recs:
            return None
        return 100.0 * sum(1 for r in recs if r.get("gold_doc") in r.get("hits", [])) / len(recs)

    api = {
        "h1": h1, "h2": h2, "h3": h3, "body": body,
        "add_figure": add_figure, "add_table": add_table,
        "code_block": code_block, "caption": caption,
        "rpr_weak_bm25": cfg_row(ret.get("bm25", []), "RPR@k", "knowledge-weak"),
        "ab_sentence": ab_sentence,
        "gold_rate": {1: gold_rate("k_strong"), 2: gold_rate("k_strong_n2"),
                      4: gold_rate("k_strong_n4"), 8: gold_rate("k_strong_n8")},
        "coverage": (read_json(os.path.join(cfg["_root"], "results", "coverage.json"))
                     if os.path.exists(os.path.join(cfg["_root"], "results", "coverage.json"))
                     else {}),
        "adaptive": (read_json(os.path.join(cfg["_root"], "results", "adaptive_analysis.json"))
                     if os.path.exists(os.path.join(cfg["_root"], "results", "adaptive_analysis.json"))
                     else {}),
        "demo": (read_json(os.path.join(cfg["_root"], "results", "demo_case.json"))
                 if os.path.exists(os.path.join(cfg["_root"], "results", "demo_case.json"))
                 else {}),
    }

    # ---- 第一遍：在草稿文档里跑一次正文，只为收集标题（目录须在正文之前生成）----
    _NUM["h1"] = _NUM["h2"] = 0
    _HEADINGS.clear()
    scratch = Document()
    write_all(scratch, rag, ret, figdir, api)
    headings = [dict(h) for h in _HEADINGS]

    # 把标题清单写到磁盘，供 toc_pages.py 从 PDF 反查页码
    res = os.path.join(cfg["_root"], "results")
    os.makedirs(res, exist_ok=True)
    with open(os.path.join(res, "headings.json"), "w", encoding="utf-8") as f:
        json.dump(headings, f, ensure_ascii=False, indent=2)

    # 第二遍：正式文档（重置编号后从头写，保证目录与正文编号一致）
    _NUM["h1"] = _NUM["h2"] = 0
    _HEADINGS.clear()
    doc = Document()
    for s in doc.sections:
        s.page_width = Cm(21.0)
        s.page_height = Cm(29.7)
        s.left_margin = Cm(2.7)
        s.right_margin = Cm(2.7)
        s.top_margin = Cm(2.54)
        s.bottom_margin = Cm(2.54)
    style = doc.styles["Normal"]
    style.font.name = BODY_EN
    style.font.size = Pt(12)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_CN)

    toc_json = os.path.join(res, "toc_pages.json")
    pages = read_json(toc_json) if os.path.exists(toc_json) else {}
    build_cover(doc)
    build_toc(doc, headings, pages)
    add_page_number(doc)
    write_all(doc, rag, ret, figdir, api)

    out = save_robust(doc)
    print(f"[report] 已生成 {out}（目录页码：{'已填' if pages else '待回填'}）")

    # 统计字数
    n = 0
    for p in doc.paragraphs:
        n += len(p.text)
    print(f"[report] 正文约 {n} 字符（不含表格内文字）")


if __name__ == "__main__":
    main()


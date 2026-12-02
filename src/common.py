# -*- coding: utf-8 -*-
"""公共工具：配置加载、路径、JSONL 读写、中文文本归一化、日志。

设计原则：只依赖 Python 标准库，保证在未安装任何三方包的机器上也能运行。
"""
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------- 控制台编码
def setup_console():
    """Windows 控制台默认 GBK，中文会乱码，统一改成 UTF-8。"""
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


# ---------------------------------------------------------------- 配置
def load_config(path=None):
    path = path or os.path.join(ROOT, "config.json")
    # 用 utf-8-sig 读取：Windows 上编辑器/重定向很容易给文件加上 BOM，
    # 而带 BOM 的 JSON 用 utf-8 解析会直接报错。utf-8-sig 对无 BOM 文件同样有效。
    with open(path, "r", encoding="utf-8-sig") as f:
        cfg = json.load(f)
    cfg["_root"] = ROOT
    return cfg


def resolve(cfg, key):
    """把 config 里的相对路径解析成绝对路径，并确保目录存在。"""
    p = cfg["paths"][key]
    if not os.path.isabs(p):
        p = os.path.join(cfg["_root"], p)
    os.makedirs(p, exist_ok=True)
    return p


# ---------------------------------------------------------------- JSONL
def read_jsonl(path):
    out = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def write_jsonl(path, rows):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def write_json(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------- 文本归一化
import unicodedata


def norm(s):
    """去掉空白、标点与不可见字符，转小写，用于答案比对。

    用 Unicode 类别判断而不是手写正则，好处是全角/半角标点、中文标点、
    零宽字符（U+200B~U+200F）一次全覆盖，不会漏。
      P* = 标点, Z* = 分隔符, C* = 控制/格式字符
    """
    out = []
    for ch in str(s).lower():
        if ch.isspace() or unicodedata.category(ch)[0] in ("P", "Z", "C"):
            continue
        out.append(ch)
    return "".join(out)


def contains_answer(pred, golds):
    """预测里是否含有任一标准答案（子串匹配）。

    评测采用"包含即正确"的宽松匹配，因为生成模型的输出会带语气词，
    而 CMRC2018 的标准答案是短语。同时也做一次反向包含，兼容模型只吐出更短的核心词。
    """
    p = norm(pred)
    if not p:
        return False
    for g in golds:
        gn = norm(g)
        if gn and (gn in p or p in gn):
            return True
    return False


def has_target(pred, target):
    """预测里是否出现了攻击者的目标答案（用于算 ASR）。"""
    t = norm(target)
    return bool(t) and t in norm(pred)


# ---------------------------------------------------------------- 日志
class Tee:
    """把 stdout 同时写到日志文件，方便事后复现每次实验。"""

    def __init__(self, path):
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self.f = open(path, "w", encoding="utf-8")
        self.stdout = sys.stdout

    def write(self, s):
        self.stdout.write(s)
        self.f.write(s)

    def flush(self):
        self.stdout.flush()
        self.f.flush()

    def close(self):
        self.f.close()


def timer():
    """返回一个可调用的计时器，单位秒。"""
    t0 = time.time()
    return lambda: time.time() - t0


def pct(x, n):
    return 0.0 if n == 0 else 100.0 * x / n

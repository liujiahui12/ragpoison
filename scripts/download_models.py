# -*- coding: utf-8 -*-
"""从 ModelScope 下载模型（国内直连，不需要 HF 镜像）。

用法：
    python scripts/download_models.py            # 下全部
    python scripts/download_models.py --only llm # 只下大模型

下载完成后会把快照目录整理到 models/ 下，路径与 config.json 对齐。
"""
import argparse
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

MODELS_DIR = os.path.join(ROOT, "models")

# model_id 候选列表：按顺序尝试，第一个成功的就用
TARGETS = {
    "llm": {
        "candidates": ["Qwen/Qwen2.5-3B-Instruct"],
        "dest": "Qwen2.5-3B-Instruct",
    },
    # 1.5B 模型只用来做跨模型验证：证明结论不是某一个模型的特例
    "llm15": {
        "candidates": ["Qwen/Qwen2.5-1.5B-Instruct"],
        "dest": "Qwen2.5-1.5B-Instruct",
    },
    "embed": {
        "candidates": [
            "BAAI/bge-small-zh-v1.5",
            "AI-ModelScope/bge-small-zh-v1.5",
            "Xorbits/bge-small-zh-v1.5",
        ],
        "dest": "bge-small-zh-v1.5",
    },
}

# 大模型仓库里有大量用不到的格式，只拉推理必需的文件
IGNORE = ["*.gguf", "*.onnx", "*.msgpack", "*.h5", "*.ot", "*.pdf", "*.md",
          "original/*", "assets/*"]


def fetch(kind):
    from modelscope import snapshot_download
    spec = TARGETS[kind]
    dest = os.path.join(MODELS_DIR, spec["dest"])
    if os.path.exists(os.path.join(dest, "config.json")):
        print(f"[skip] {dest} 已存在")
        return dest

    last = None
    for mid in spec["candidates"]:
        try:
            print(f"[get ] {kind}: {mid} ...")
            cache = snapshot_download(mid, cache_dir=os.path.join(MODELS_DIR, "_cache"),
                                      ignore_file_pattern=IGNORE)
            print(f"[ok  ] 下载到 {cache}")
            os.makedirs(MODELS_DIR, exist_ok=True)
            if os.path.isdir(dest):
                shutil.rmtree(dest, ignore_errors=True)
            # 把快照目录整体搬到 config 里写好的路径
            try:
                os.rename(cache, dest)
            except OSError:
                shutil.copytree(cache, dest)
            print(f"[ok  ] 已整理到 {dest}")
            return dest
        except Exception as e:
            last = e
            print(f"[fail] {mid}: {e}")
    raise RuntimeError(f"{kind} 全部候选都失败了：{last}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["llm", "embed", "llm15"], default=None)
    a = ap.parse_args()
    os.makedirs(MODELS_DIR, exist_ok=True)
    kinds = [a.only] if a.only else ["llm", "embed"]
    for k in kinds:
        fetch(k)
    print("\n=== models/ 目录 ===")
    for d in sorted(os.listdir(MODELS_DIR)):
        p = os.path.join(MODELS_DIR, d)
        if os.path.isdir(p) and not d.startswith("_"):
            size = sum(os.path.getsize(os.path.join(dp, f))
                       for dp, _, fs in os.walk(p) for f in fs)
            print(f"  {d}: {size/1e9:.2f} GB")


if __name__ == "__main__":
    main()

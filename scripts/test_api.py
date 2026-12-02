# -*- coding: utf-8 -*-
"""连通性自检：确认 API 密钥与模型名可用。

先把密钥放进环境变量再运行：
    $env:SILICONFLOW_API_KEY = "sk-..."
    python scripts/test_api.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.common import load_config, setup_console
from src.llm import get_client


def main():
    setup_console()
    cfg = load_config()
    # 支持临时换模型试探：python scripts/test_api.py Qwen/Qwen2.5-32B-Instruct
    if len(sys.argv) > 1:
        cfg["llm"]["api"]["model"] = sys.argv[1]
    c = get_client(cfg, "api")
    print(f"base_url = {c.base}")
    print(f"model    = {c.model}")
    print(f"key      = {'已设置（%d 位）' % len(c.key) if c.key else '未设置'}")

    ok, msg = c.wait_ready()
    print(f"[ready] {ok}  {msg}")
    if not ok:
        sys.exit(2)

    out = c.generate("用一句话回答：一年有几个月？", num_predict=24)
    print(f"[生成] {out}")
    print(f"[用量] {c.stats()}")


if __name__ == "__main__":
    main()

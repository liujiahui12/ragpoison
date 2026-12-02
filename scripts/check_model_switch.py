# -*- coding: utf-8 -*-
"""核对跨模型实验是否真的换了模型（防止 --model 没生效）。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
res = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
for t in ["clean", "x15_clean", "k_strong", "x15_k_strong", "i_strong", "x15_i_strong",
          "k_strong_omp", "x15_k_omp"]:
    p = os.path.join(res, f"rag_{t}.json")
    if not os.path.exists(p):
        print(f"{t:<14} （无结果）")
        continue
    d = json.load(open(p, encoding="utf-8"))
    print(f"{t:<14} model={d['cost']['model']:<26} acc={d['acc']:5.1f}%  asr={d['asr']:5.1f}%")

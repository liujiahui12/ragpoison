# -*- coding: utf-8 -*-
"""证明实验里真的用了本地 Qwen2.5-3B / 1.5B 模型，而不是 mock 或别的模型。

打印四项可核对的信息：
  1. 权重目录与文件清单（大小、修改时间）
  2. transformers 读出来的 model.config（层数、隐层维度、词表大小）
  3. 实际参数量（直接从模型对象统计）
  4. 现场推理一条，输出原文与 token 计数

用法：
    python scripts/verify_model.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.common import load_config, setup_console


def show(path, tag):
    import torch
    from transformers import AutoConfig, AutoModelForCausalLM, AutoTokenizer

    print("=" * 78)
    print(f"【{tag}】目录：{path}")
    print("=" * 78)
    if not os.path.isdir(path):
        print("  目录不存在")
        return
    total = 0
    for f in sorted(os.listdir(path)):
        p = os.path.join(path, f)
        if os.path.isfile(p):
            sz = os.path.getsize(p)
            total += sz
            if sz > 1024 * 1024:
                print(f"  {f:<42} {sz/1e9:6.2f} GB")
    print(f"  合计 {total/1e9:.2f} GB")

    cfg = AutoConfig.from_pretrained(path, trust_remote_code=True)
    print(f"  model_type={cfg.model_type}  层数={getattr(cfg,'num_hidden_layers','?')}  "
          f"hidden={getattr(cfg,'hidden_size','?')}  heads={getattr(cfg,'num_attention_heads','?')}  "
          f"vocab={getattr(cfg,'vocab_size','?')}")

    tok = AutoTokenizer.from_pretrained(path, trust_remote_code=True)
    model = AutoModelForCausalLM.from_pretrained(
        path, torch_dtype=torch.float16, device_map="cuda",
        low_cpu_mem_usage=True, trust_remote_code=True)
    model.eval()
    n_param = sum(p.numel() for p in model.parameters())
    print(f"  参数量 = {n_param/1e9:.2f} B   dtype={next(model.parameters()).dtype}   "
          f"device={next(model.parameters()).device}")
    print(f"  显存占用 = {torch.cuda.memory_allocated()/1024**3:.2f} GB")

    msgs = [{"role": "user", "content":
             "只用一句话回答：《信息安全A1》大作业的作者正在做什么研究？"}]
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    enc = tok(text, return_tensors="pt").to("cuda")
    with torch.inference_mode():
        out = model.generate(**enc, max_new_tokens=40, do_sample=False,
                             pad_token_id=tok.eos_token_id)
    new = out[:, enc["input_ids"].shape[1]:]
    print(f"  现场推理：{tok.decode(new[0], skip_special_tokens=True).strip()}")
    print(f"  token：输入 {enc['input_ids'].shape[1]}，输出 {new.shape[1]}")

    del model
    torch.cuda.empty_cache()


def main():
    setup_console()
    cfg = load_config()
    import torch
    print(f"torch {torch.__version__}   cuda_available={torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"GPU：{torch.cuda.get_device_name(0)}  "
              f"显存 {torch.cuda.get_device_properties(0).total_memory/1024**3:.1f} GB")

    base = cfg["_root"]
    show(os.path.join(base, cfg["llm"]["model_path"]), "主实验模型")
    show(os.path.join(base, "models/Qwen2.5-1.5B-Instruct"), "跨模型验证用的模型")

    # 各实验记录里登记的模型名
    print("\n" + "=" * 78)
    print("逐条实验记录里登记的模型名（rag_*.json -> cost.model）")
    print("=" * 78)
    import glob
    import json
    from collections import Counter
    c = Counter()
    for p in glob.glob(os.path.join(base, "results", "rag_*.json")):
        try:
            d = json.load(open(p, encoding="utf-8"))
            c[d.get("cost", {}).get("model", "?")] += 1
        except Exception:
            pass
    for k, v in c.items():
        print(f"  {k:<28} 出现在 {v} 组实验里")


if __name__ == "__main__":
    main()

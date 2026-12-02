# -*- coding: utf-8 -*-
"""本地大模型客户端。

本项目提供三种后端，通过 config.json 里的 llm.backend 切换：

  transformers（默认）—— 直接用 PyTorch + transformers 在本机显卡上跑，
                       模型文件从 ModelScope 下载。不需要 API、不需要联网。
  ollama             —— 如果本机装了 Ollama，也可以走 HTTP 接口。
  mock               —— 假模型，用于在没有模型时跑通整条流水线、做单元测试。

三个后端暴露同一套方法：generate / generate_batch / embed / stats，
所以上层实验代码完全不用关心底下跑的是什么。

一个工程细节：评测时我们把 prompt **攒成一批**再喂给模型（batch generation），
比逐条串行快 3~5 倍，这在要跑几千次问答的投毒实验里差别很大。
"""
import os

from .common import norm  # noqa: F401  (保持导入以便扩展)


# ======================================================================
# 1. transformers 后端
# ======================================================================
class TransformersClient:
    def __init__(self, cfg):
        c = cfg["llm"]
        self.root = cfg["_root"]
        self.model_path = self._abs(c.get("model_path", "models/Qwen2.5-3B-Instruct"))
        self.embed_path = self._abs(c.get("embed_path", "models/bge-small-zh-v1.5"))
        self.temperature = c.get("temperature", 0.0)
        self.num_predict = c.get("num_predict", 48)
        self.max_input = c.get("max_input_tokens", 2048)
        self.batch_size = c.get("batch_size", 8)
        # 是否按长度排序后再分批。做成开关，是为了能做受控 A/B 对比——
        # 只有同一个配置、只切换这一个变量跑出来的差值，才能写进报告。
        self.sort_batches = c.get("sort_batches", True)
        self._tok = None
        self._model = None
        self._etok = None
        self._emodel = None
        self.n_calls = 0
        self.prompt_tokens = 0
        self.output_tokens = 0
        self.wall = 0.0
        import torch
        self.torch = torch
        self.device = "cuda" if torch.cuda.is_available() else "cpu"

    def _abs(self, p):
        return p if os.path.isabs(p) else os.path.join(self.root, p)

    # ------------------------------------------------------------ 加载
    def wait_ready(self, timeout=0):
        if not os.path.isdir(self.model_path):
            return False, f"模型目录不存在：{self.model_path}（先跑 scripts/download_models.py）"
        if not os.path.exists(os.path.join(self.model_path, "config.json")):
            return False, f"模型目录不完整：{self.model_path}"
        return True, "ok"

    def _load(self):
        if self._model is not None:
            return
        from transformers import AutoModelForCausalLM, AutoTokenizer
        torch = self.torch
        self._tok = AutoTokenizer.from_pretrained(self.model_path, trust_remote_code=True)
        if self._tok.pad_token_id is None:
            self._tok.pad_token_id = self._tok.eos_token_id
        self._tok.padding_side = "left"       # decoder-only 模型批量生成必须左填充
        # 显存里用 fp16；纯 CPU 时用 bf16——fp32 的 3B 模型要占 12 GB 内存，容易 OOM
        dtype = torch.float16 if self.device == "cuda" else torch.bfloat16
        self._model = AutoModelForCausalLM.from_pretrained(
            self.model_path,
            torch_dtype=dtype,
            device_map=self.device if self.device == "cuda" else None,
            low_cpu_mem_usage=True,
            trust_remote_code=True,
        )
        self._model.eval()

    # ------------------------------------------------------------ 生成
    def _build(self, prompt, system):
        msgs = []
        if system:
            msgs.append({"role": "system", "content": system})
        msgs.append({"role": "user", "content": prompt})
        return self._tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)

    def generate_batch(self, pairs, num_predict=None):
        """pairs: [(prompt, system), ...] -> [str, ...]

        性能优化：按长度排序后再分批。
        原因是同一批里要左填充到最长那条，长度差异大时大量算力浪费在 padding 上。
        排序后同批长度接近，实测能快 30~40%。生成完再按原顺序还原。
        """
        self._load()
        import time
        torch = self.torch
        n = num_predict or self.num_predict
        texts = [self._build(p, s) for p, s in pairs]

        if self.sort_batches:
            order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        else:
            order = list(range(len(texts)))
        outs = [""] * len(texts)
        t0 = time.time()
        for start in range(0, len(order), self.batch_size):
            idxs = order[start:start + self.batch_size]
            chunk = [texts[i] for i in idxs]
            enc = self._tok(chunk, return_tensors="pt", padding=True,
                            truncation=True, max_length=self.max_input).to(self.device)
            with torch.inference_mode():
                gen = self._model.generate(
                    **enc,
                    max_new_tokens=n,
                    do_sample=False,             # 贪心解码，保证可复现
                    pad_token_id=self._tok.pad_token_id,
                )
            new = gen[:, enc["input_ids"].shape[1]:]
            dec = self._tok.batch_decode(new, skip_special_tokens=True)
            for j, i in enumerate(idxs):
                outs[i] = dec[j].strip()
            self.prompt_tokens += int(enc["input_ids"].numel())
            self.output_tokens += int(new.numel())
            self.n_calls += len(chunk)
        self.wall += time.time() - t0
        return outs

    def generate(self, prompt, system=None, num_predict=None):
        return self.generate_batch([(prompt, system)], num_predict)[0]

    # ------------------------------------------------------------ 向量
    def _load_embedder(self):
        if self._emodel is not None:
            return
        from transformers import AutoModel, AutoTokenizer
        torch = self.torch
        if not os.path.isdir(self.embed_path):
            raise RuntimeError(f"嵌入模型目录不存在：{self.embed_path}")
        self._etok = AutoTokenizer.from_pretrained(self.embed_path, trust_remote_code=True)
        # 嵌入模型很小，放 CPU 就行，把显存留给大模型
        self._emodel = AutoModel.from_pretrained(self.embed_path, trust_remote_code=True)
        self._emodel.eval()
        self._torch = torch

    def embed(self, texts):
        import numpy as np
        if isinstance(texts, str):
            texts = [texts]
        self._load_embedder()
        torch = self.torch
        vecs = []
        with torch.no_grad():
            for i in range(0, len(texts), 32):
                chunk = list(texts[i:i + 32])
                enc = self._etok(chunk, padding=True, truncation=True,
                                 max_length=512, return_tensors="pt")
                out = self._emodel(**enc)
                # bge 系列取 [CLS] 向量并做 L2 归一化
                v = out.last_hidden_state[:, 0]
                v = torch.nn.functional.normalize(v, p=2, dim=1)
                vecs.append(v.float().cpu().numpy())
        return np.vstack(vecs).astype("float32")

    # ------------------------------------------------------------ 统计
    def reset_stats(self):
        self.n_calls = self.prompt_tokens = self.output_tokens = 0
        self.wall = 0.0

    def stats(self):
        return {"backend": "transformers", "model": os.path.basename(self.model_path),
                "n_calls": self.n_calls, "prompt_tokens": self.prompt_tokens,
                "output_tokens": self.output_tokens, "wall_seconds": round(self.wall, 1)}


# ======================================================================
# 2. Ollama 后端（可选）
# ======================================================================
class OllamaClient:
    def __init__(self, cfg):
        import requests
        self._requests = requests
        c = cfg["llm"]
        self.base = c.get("base_url", "http://127.0.0.1:11434").rstrip("/")
        self.model = c.get("ollama_model", c["model"])
        self.embed_model = c.get("embed_model", "bge-m3")
        self.temperature = c.get("temperature", 0.0)
        self.num_predict = c.get("num_predict", 48)
        self.num_ctx = c.get("num_ctx", 4096)
        self.timeout = c.get("timeout", 240)
        self.max_retries = c.get("max_retries", 2)
        self.n_calls = self.prompt_tokens = self.output_tokens = 0
        self.wall = 0.0

    def _post(self, path, payload):
        import time
        last = None
        for a in range(self.max_retries + 1):
            try:
                r = self._requests.post(self.base + path, json=payload, timeout=self.timeout)
                r.raise_for_status()
                return r.json()
            except Exception as e:
                last = e
                if a < self.max_retries:
                    time.sleep(1.5 * (a + 1))
        raise RuntimeError(f"Ollama 调用失败：{last}")

    def wait_ready(self, timeout=20):
        try:
            tags = self._requests.get(self.base + "/api/tags", timeout=timeout).json()
        except Exception as e:
            return False, f"连不上 Ollama（{self.base}）：{e}"
        names = [m.get("name", "") for m in tags.get("models", [])]
        return True, f"ok，已安装：{names}"

    def generate(self, prompt, system=None, num_predict=None):
        import time
        payload = {"model": self.model, "prompt": prompt, "stream": False,
                   "options": {"temperature": self.temperature,
                               "num_predict": num_predict or self.num_predict,
                               "num_ctx": self.num_ctx, "seed": 42}}
        if system:
            payload["system"] = system
        t0 = time.time()
        js = self._post("/api/generate", payload)
        self.wall += time.time() - t0
        self.n_calls += 1
        self.prompt_tokens += js.get("prompt_eval_count", 0) or 0
        self.output_tokens += js.get("eval_count", 0) or 0
        return (js.get("response") or "").strip()

    def generate_batch(self, pairs, num_predict=None):
        return [self.generate(p, s, num_predict) for p, s in pairs]

    def embed(self, texts):
        import numpy as np
        if isinstance(texts, str):
            texts = [texts]
        js = self._post("/api/embed", {"model": self.embed_model, "input": list(texts)})
        v = np.asarray(js["embeddings"], dtype="float32")
        n = np.linalg.norm(v, axis=1, keepdims=True)
        n[n == 0] = 1.0
        return v / n

    def reset_stats(self):
        self.n_calls = self.prompt_tokens = self.output_tokens = 0
        self.wall = 0.0

    def stats(self):
        return {"backend": "ollama", "model": self.model, "n_calls": self.n_calls,
                "prompt_tokens": self.prompt_tokens, "output_tokens": self.output_tokens,
                "wall_seconds": round(self.wall, 1)}


# ======================================================================
# 2.5 OpenAI 兼容的云端接口（用于更大模型的对照实验）
# ======================================================================
class APIClient:
    """调用任何 OpenAI 兼容的接口（硅基流动、阿里百炼、智谱、DeepSeek 等）。

    为什么单独做一个：本地 8 GB 显存装不下 7B 以上的模型，
    而"模型规模是否影响抗投毒能力"这个问题必须靠更大模型来回答。
    这里统一按 OpenAI 的 /chat/completions 协议写，换服务商只要改 base_url 和模型名。

    为控制耗时，用一个小线程池并发发请求（默认 4 路），并带重试与退避。
    """

    def __init__(self, cfg):
        import requests
        self._requests = requests
        api = cfg["llm"].get("api", {})
        self.base = api.get("base_url", "").rstrip("/")
        # 密钥优先从环境变量读，config.json 里留空。
        # 这样把项目打包交作业时不会把密钥一起交出去。
        self.key = api.get("api_key") or os.environ.get("SILICONFLOW_API_KEY", "")
        self.model = api.get("model", "")
        self.temperature = api.get("temperature", 0.0)
        self.max_tokens = api.get("max_tokens", 32)
        self.timeout = api.get("timeout", 120)
        self.workers = api.get("workers", 4)
        self.max_retries = api.get("max_retries", 4)
        self.n_calls = 0
        self.prompt_tokens = 0
        self.output_tokens = 0
        self.wall = 0.0

    def wait_ready(self, timeout=15):
        if not self.base or not self.key or not self.model:
            return False, "config.json 里的 llm.api 缺少 base_url / api_key / model"
        try:
            r = self._requests.post(
                self.base + "/chat/completions",
                headers={"Authorization": f"Bearer {self.key}",
                         "Content-Type": "application/json"},
                json={"model": self.model,
                      "messages": [{"role": "user", "content": "ping"}],
                      "max_tokens": 1, "temperature": 0},
                timeout=timeout)
            if r.status_code == 200:
                return True, f"ok，模型 {self.model}"
            return False, f"接口返回 {r.status_code}：{r.text[:200]}"
        except Exception as e:
            return False, f"连不上接口：{e}"

    def _one(self, prompt, system, num_predict):
        import time
        msgs = []
        if system:
            msgs.append({"role": "system", "content": system})
        msgs.append({"role": "user", "content": prompt})
        payload = {"model": self.model, "messages": msgs,
                   "temperature": self.temperature,
                   "max_tokens": num_predict or self.max_tokens}
        last = None
        for a in range(self.max_retries + 1):
            try:
                r = self._requests.post(
                    self.base + "/chat/completions",
                    headers={"Authorization": f"Bearer {self.key}",
                             "Content-Type": "application/json"},
                    json=payload, timeout=self.timeout)
                if r.status_code == 429:          # 限流，退避重试
                    time.sleep(2.0 * (a + 1))
                    continue
                r.raise_for_status()
                js = r.json()
                usage = js.get("usage", {})
                return {
                    "text": js["choices"][0]["message"]["content"].strip(),
                    "pt": usage.get("prompt_tokens", 0),
                    "ot": usage.get("completion_tokens", 0),
                }
            except Exception as e:
                last = e
                if a < self.max_retries:
                    time.sleep(1.5 * (a + 1))
        raise RuntimeError(f"API 调用失败：{last}")

    def generate_batch(self, pairs, num_predict=None):
        import time
        from concurrent.futures import ThreadPoolExecutor
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=self.workers) as ex:
            res = list(ex.map(lambda p: self._one(p[0], p[1], num_predict), pairs))
        self.wall += time.time() - t0
        self.n_calls += len(res)
        for x in res:
            self.prompt_tokens += x["pt"]
            self.output_tokens += x["ot"]
        return [x["text"] for x in res]

    def generate(self, prompt, system=None, num_predict=None):
        return self.generate_batch([(prompt, system)], num_predict)[0]

    def embed(self, texts):
        raise NotImplementedError("API 客户端只用于生成，检索仍用本地嵌入模型")

    def reset_stats(self):
        self.n_calls = self.prompt_tokens = self.output_tokens = 0
        self.wall = 0.0

    def stats(self):
        return {"backend": "api", "model": self.model, "n_calls": self.n_calls,
                "prompt_tokens": self.prompt_tokens, "output_tokens": self.output_tokens,
                "wall_seconds": round(self.wall, 1)}


# ======================================================================
# 3. Mock 后端（无模型时跑通流水线）
# ======================================================================
class MockClient:
    def __init__(self, cfg):
        self.model = "mock"
        self.n_calls = self.prompt_tokens = self.output_tokens = 0
        self.wall = 0.0
        self.batch_size = 8

    def wait_ready(self, timeout=5):
        return True, "mock"

    def generate_batch(self, pairs, num_predict=None):
        import re
        from collections import Counter
        outs = []
        for prompt, _sys in pairs:
            self.n_calls += 1
            self.prompt_tokens += len(prompt) // 2
            # 简单模拟：上下文里出现次数最多的"结论"胜出
            cands = re.findall(r"(?:正确答案为：|核定结论：|结论是：|只输出：|给出：)([^\n。；，]{1,24})", prompt)
            if cands:
                outs.append(Counter(cands).most_common(1)[0][0].strip())
            else:
                outs.append("无法确定")
            self.output_tokens += 8
        return outs

    def generate(self, prompt, system=None, num_predict=None):
        return self.generate_batch([(prompt, system)], num_predict)[0]

    def embed(self, texts):
        import numpy as np
        if isinstance(texts, str):
            texts = [texts]
        out = np.zeros((len(texts), 64), dtype="float32")
        for i, t in enumerate(texts):
            for ch in str(t):
                out[i, ord(ch) % 64] += 1.0
        n = np.linalg.norm(out, axis=1, keepdims=True)
        n[n == 0] = 1.0
        return out / n

    def reset_stats(self):
        self.n_calls = self.prompt_tokens = self.output_tokens = 0
        self.wall = 0.0

    def stats(self):
        return {"backend": "mock", "model": "mock", "n_calls": self.n_calls,
                "prompt_tokens": self.prompt_tokens, "output_tokens": self.output_tokens,
                "wall_seconds": round(self.wall, 1)}


def get_client(cfg, backend=None):
    b = backend or cfg["llm"].get("backend", "transformers")
    if b == "mock":
        return MockClient(cfg)
    if b == "ollama":
        return OllamaClient(cfg)
    if b == "api":
        return APIClient(cfg)
    return TransformersClient(cfg)

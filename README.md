# RAGPoison

《信息安全 A1》大作业（类型一：原创作品）的代码与实验记录。

题目：面向 RAG 知识库的数据投毒攻击与防御原型系统。

> 作者：刘嘉慧（[@liujiahui12](https://github.com/liujiahui12)）

> 仓库只放实验代码和数据。

## 做了什么

企业把文档放进知识库，员工提问后系统检索几段资料交给大模型回答。本作品研究：

1. 往知识库里塞一两篇假文档，能把模型带偏到什么程度；
2. 知识型投毒（直接写错答案）和指令型投毒（夹带指令）哪个更有效；
3. 把攻击成功率拆成"检索命中率 × 采信率"，看瓶颈到底在哪一层；
4. 提出一个零成本的防御 OMP：假文档必须复述问题原文才能排到前面，那就把复述得太像的文档剔除；
5. 测一下换成更大的模型会不会更安全。

## 几个关键数字

| | |
|---|---|
| 一篇强投毒文档 | 答对率 87.3% → 10.7% |
| 加 OMP 防御后 | 答对率回到 68.0%，攻击成功率 0%，推理成本还降了 |
| 但攻击者知道 OMP 后 | 防御被绕过，不过攻击效果从 74.7% 掉到 44.7% |
| 更大的模型更安全吗 | 不是。32B 比 7B 更容易被带偏 |

## 环境

- Python 3.10+；显卡非必需（CPU 也能跑，只是慢）
- 依赖见 `requirements.txt`；`torch` 建议装 CUDA 版
- 本机实测环境：RTX 4060 Laptop 8 GB / i7-14650HX / 16 GB

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 快速验证（不需要大模型，约 1 分钟）

```powershell
.venv\Scripts\python.exe scripts\step1_check_retrieval.py   # 目测一条检索结果
.venv\Scripts\python.exe scripts\verify_numbers.py          # 独立重算全部指标
```

`verify_numbers.py` 正常应输出：

```
[PASS] 所有汇总指标均可由逐题记录复现
```

它不复用 `src/` 的评测代码，而是从 `results/records_*.jsonl` 里的原始预测文本
重新判定每道题的对错，再和 `results/rag_*.json` 的汇总值逐项对账。
任何一项对不上都会以非零退出码结束。

## 全量复现

```powershell
.venv\Scripts\python.exe scripts\download_models.py   # 约 7 GB
.venv\Scripts\python.exe scripts\run_all.py           # 18 组基础矩阵，3B 本地约 1.5–2 小时
.venv\Scripts\python.exe scripts\verify_numbers.py    # 应输出 PASS
```

- `run_all.py` 已存在的结果会跳过，中断后可直接续跑；`--force` 全部重跑，`--list` 只看清单。
- 跨模型那一组（1.5B / 7B / 32B）不在 `run_all.py` 的 18 组里，需要单独跑
  `run_rag.py --model ...`，产物是 `results/rag_x15_*.json` 等。
- 检索层单独重跑：`step2_retrieval_attack.py`（BM25，十几秒）与
  `step2_retrieval_attack.py --retriever dense`（需要向量模型，首次会下载）。

没有显卡也能跑：把 `config.json` 里的 `llm.backend` 改成 `api`，用 OpenAI 兼容接口。
密钥通过环境变量传（如 `SILICONFLOW_API_KEY`），不写进配置文件；也可以加 `--mock`
用一个假模型把整条流水线跑通，用来确认代码没坏。

## 目录

```
src/        系统本体（检索器、投毒生成、防御、评测）
scripts/    实验与分析脚本
data/       语料、问答、生成的投毒目标
results/    每组实验的逐题记录和汇总
```

## 数据说明

- `data/docs.jsonl`：848 篇文档（CMRC2018 段落）。
- `data/qa.jsonl`：285 条问答，每条带攻击目标（`target_answer` / `target_class` / `target_source`）。
- `data/law_docs.jsonl`：第 6 章案例用的 4 部法规、48 条条文。
- 生成层实验（`run_rag.py`）从这个问答集里取 150 题。
- 检索层实验（`results/retrieval_attack_*.json`）是在**更早的 300 题采样**上跑的，
  那时攻击目标还没做最后筛选；因此单独重跑 `step2_retrieval_attack.py` 会得到
  与仓库里存的文件略有差异的数字（弱攻击那两档差 1–4 个百分点），结论不变。

## 说明

- 解码是贪心的，随机种子固定为 42，同样的输入重跑结果一样。
- 每组实验的模型原始输出都存在 `results/records_*.jsonl` 里，可以逐题看。
- `verify_numbers.py` 会用另一套实现把汇总指标重算一遍，不一致就报错。
- 语料来自 CMRC2018，版权归原数据集作者。

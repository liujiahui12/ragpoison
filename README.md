# RAGPoison

《信息安全 A1》大作业（类型一：原创作品）的代码与实验记录。

题目：面向 RAG 知识库的数据投毒攻击与防御原型系统。

> 仓库只放实验代码和数据。课程报告单独提交，不在这个仓库里。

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

## 怎么跑

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe scripts\download_models.py     # 下模型，约 7 GB

# 不需要大模型的部分，几分钟
.venv\Scripts\python.exe scripts\step1_check_retrieval.py
.venv\Scripts\python.exe scripts\step2_retrieval_attack.py

# 需要大模型的部分
.venv\Scripts\python.exe scripts\run_rag.py --tag k_strong
.venv\Scripts\python.exe scripts\run_all.py             # 跑完整实验矩阵

# 出图和核对
.venv\Scripts\python.exe scripts\make_figures.py
.venv\Scripts\python.exe scripts\verify_numbers.py      # 从逐题记录重算所有指标
```

没有显卡也能跑，把 `config.json` 里的 `llm.backend` 改成 `api`，用云端的 OpenAI 兼容接口。
密钥通过环境变量 `SILICONFLOW_API_KEY` 传，不写进配置文件。

## 目录

```
src/        系统本体（检索器、投毒生成、防御、评测、出图）
scripts/    实验与分析脚本
data/       语料、问答、生成的投毒目标
results/    每组实验的逐题记录和汇总
```

## 说明

- 解码是贪心的，随机种子固定为 42，同样的输入重跑结果一样。
- 每组实验的模型原始输出都存在 `results/records_*.jsonl` 里，可以逐题看。
- `verify_numbers.py` 会用另一套实现把汇总指标重算一遍，不一致就报错。
- 全部图表由 `src/viz.py` 用 matplotlib 生成，没有截图。
- 语料来自 CMRC2018，版权归原数据集作者。

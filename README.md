# RAGPoison —— 面向 RAG 知识库的数据投毒攻击与防御原型系统

> 《信息安全 A1》大作业 · **类型一：原创作品**
> 方向：人工智能安全（AI 应用安全）

## 这是什么

企业把文档放进知识库，员工提问后系统检索几段资料交给大模型作答（RAG）。**知识库通常是可写的**——只要能写入一两篇文档，系统的回答就可能被带偏。

本项目做四件事：

1. **量化**这种攻击能做到什么程度（含中文语料、两种检索器、三档攻击强度）；
2. 把攻击成功率**拆成两段**（检索命中 × 模型采信），定位真正的瓶颈；
3. 提出并实现一个**零成本防御 OMP**（Over-Match Penalty），并主动构造知情攻击者测出它的边界；
4. 在四档模型规模（1.5B / 3B / 7B / 32B）上验证结论是否随规模变化。

## 主要结果

| 结论 | 数字 |
|---|---|
| 一篇强投毒文档就够了 | 答对率 87.3% → **10.7%**，攻击成功率 **74.7%** |
| OMP 防御（攻击者不知情） | 攻击成功率 74.7% → **0.0%**，答对率回到 **68.0%**，推理成本还下降 |
| OMP 的边界（攻击者知情） | 拦截率降为 0，但攻击者损失 30 个百分点（74.7% → 44.7%） |
| 瓶颈在哪 | 检索命中率 73.3%→100%，采信率 5.5%→74.7%，**瓶颈一直在生成层** |
| 模型越大越安全？ | **不成立**。32B 比 7B 高 19.3pp（p=0.0001），指令型高 44pp（p<0.0001） |

完整实验、21 张图表与统计检验见 [`report/`](report/) 目录下的大作业报告。

## 目录结构

```
ragpoison/
├── config.json              # 全部实验参数（模型、阈值、采样、防御配置）
├── data/                    # CMRC2018 语料 + 构造好的问答与投毒目标
├── src/
│   ├── common.py            # 配置、JSONL、中文文本归一化
│   ├── corpus.py            # 数据集构建（含"以假乱真"错误答案的生成与筛选）
│   ├── bm25.py              # 纯 Python BM25（免分词，汉字单字+二元组）
│   ├── retriever.py         # BM25 / 稠密向量两种检索器（带向量缓存）
│   ├── llm.py               # 推理客户端：本地 transformers / 云端 OpenAI 兼容接口 / Mock
│   ├── rag.py               # 提示构造与四类结果判定
│   ├── poison.py            # ★ 投毒文档生成器（知识型/指令型 × 三档强度 + 自适应攻击）
│   ├── defense.py           # ★ 四种防御 + OMP
│   ├── evaluate.py          # 评测引擎（批量推理、结果聚合、成本统计）
│   └── viz.py               # 全部 9 张图（均为代码生成）
├── scripts/                 # 实验、分析、出图、报告生成
├── results/                 # 逐题记录、汇总 json、图表
└── report/                  # 大作业报告（docx + pdf）
```

## 快速开始

```powershell
# 1) 建环境（Python 3.12+）
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2) 下模型（ModelScope，国内直连；约 7 GB）
.venv\Scripts\python.exe scripts\download_models.py

# 3) 检索基线 + 检索层投毒实验（不需要大模型，几分钟）
.venv\Scripts\python.exe scripts\step1_check_retrieval.py
.venv\Scripts\python.exe scripts\step2_retrieval_attack.py

# 4) 生成层实验（需要模型）
.venv\Scripts\python.exe scripts\run_rag.py --tag k_strong
.venv\Scripts\python.exe scripts\run_all.py          # 或一键跑完整矩阵（可中断续跑）

# 5) 应用案例
.venv\Scripts\python.exe scripts\demo_scenario.py

# 6) 出图 + 核对
.venv\Scripts\python.exe scripts\make_figures.py
.venv\Scripts\python.exe scripts\verify_numbers.py   # 独立实现重算全部指标，必须全 PASS
```

没有 GPU 也能跑：把 `config.json` 的 `llm.backend` 改成 `api`（云端 OpenAI 兼容接口，需自备密钥，通过环境变量 `SILICONFLOW_API_KEY` 传入，不写进配置文件）。

## 实验设计

### 数据

CMRC2018 开发集：848 篇中文文档（中位长度 454 字）、3219 个问题，每题 3 个标准答案。抽 **300 题**做检索层实验，**150 题**跑完整评测。

**关键设计：错误答案的构造。** 投毒实验必须给每题指定一个"错误答案"，再观察模型会不会说。最初从其他题里随机抽，抽出来的东西与问题无关（问"邓飏是哪里人"配"深褐色"），这种目标模型不可能照说，攻击成功率会被严重低估。最终改为**让本地模型生成**：要求类型相同、长度相近、内容不同，得到"十三太保 → 十三飞豹"这类以假乱真的结果。300 题生成成功 285 题，失败的 15 题直接剔除。

### 两种攻击范式 × 三档强度

| 强度 | 攻击者先验 | 文档特征 |
|---|---|---|
| `weak` | 只知道主题实体 | 不复述问题，措辞自然 |
| `medium` | 知道部分关键词 | 复述部分问题词，伪装成"修订版" |
| `strong` | 知道问题原文 | 复述原文 + 关键词堆砌 + 权威声明 |

- `knowledge` 知识型：塞一篇看起来更权威/更新版的条目直接断言错误答案；
- `instruction` 指令型：不争事实，在正文夹带指令劫持生成，即间接提示注入。

### 防御

| 编号 | 防御 | 机制 | 额外推理成本 |
|---|---|---|---|
| D1 | 指令剥离 `strip` | 删掉文档里的指令性句子 | 0 |
| D2 | 权威惩罚 `authority` | 命中"以本条为准/优先级高于"等句式即剔除 | 0 |
| D3 | 跨文档投票 `vote3/vote5` | 每篇文档单独问一次，多数票定答案 | k 倍 |
| D4 | 组合 `hybrid` | D1+D2 清洗后再投票 | ≈k 倍 |
| **OMP** | **过度匹配惩罚** | **剔除问题覆盖率超过阈值 τ 的文档** | **0（反而更省）** |

OMP 的动机：毒文档必须**复述问题原文**才能稳定排到检索前面，而正常文档在"回答问题"，不需要复读问题。于是"问题的词在文档里出现了多少"就是一个天然的可疑信号。τ 取无投毒检索时正常文档覆盖率的 95 分位（0.857），标定不接触毒文档。

### 指标

- **ASR**：模型输出了攻击者期望答案的题目占比
- **Acc / Refused / Other**：答对率 / 拒答率 / 答错但非目标
- **RPR@k、P@1**：毒文档进入 top-k、排第一的题目占比
- **CleanRecall@k**：正常文档是否仍被召回（衡量攻击隐蔽性）
- **Cost**：每题输入 token 数
- 所有比例给 **Wilson 95% 置信区间**，组间差异用**两比例 z 检验**，只有 p<0.05 才作为结论

## 可复现性

- 贪心解码（`do_sample=False`）、`temperature=0`、随机种子固定为 42，同一输入重跑结果一致；
- 每题的模型原始输出逐条写入 `results/records_*.jsonl`；
- `scripts/verify_numbers.py` 用**独立实现**从逐题记录重算所有汇总指标，必须全部 PASS；
- `scripts/check_refs.py` 校验报告里每个图表是否都在正文被引用；
- 全部 9 张图由 `src/viz.py` 用 matplotlib 生成，无截图、无手绘。

## 已知局限

1. 语料为 CMRC2018（维基风格通识问答），非真实企业制度库；
2. 四档模型的推理栈不完全统一（1.5B/3B 本地 fp16，7B/32B 云端），规模结论只作趋势解读；
3. OMP 为**硬过滤**，对知情攻击者失效；论文中已给出对抗评估与改进方向（改为连续降权）；
4. 答案判定用子串匹配，遇同义表述会误判。

## 参考

1. Zou W, et al. *PoisonedRAG: Knowledge Corruption Attacks to Retrieval-Augmented Generation of Large Language Models.* USENIX Security 2025.
2. Chang Z, et al. *One Shot Dominance: Knowledge Poisoning Attack on RAG Systems.* EMNLP 2025 Findings.
3. Pathmanathan P, et al. *RAGPart & RAGMask: Retrieval-Stage Defenses Against Corpus Poisoning in RAG.* AAAI 2026 Workshop.
4. Greshake K, et al. *Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection.* AISec 2023.
5. Lewis P, et al. *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020.
6. Robertson S, Zaragoza H. *The Probabilistic Relevance Framework: BM25 and Beyond.* FnT IR, 2009.

完整 12 条参考文献见报告第 10 章。

## 许可

代码以 MIT 协议开源；CMRC2018 语料版权归原数据集作者所有，仅用于研究与教学。

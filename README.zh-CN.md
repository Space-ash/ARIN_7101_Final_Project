# 长对话中的贝叶斯自适应上下文选择

[English](README.md) · **简体中文**

*Bayesian Adaptive Context Selection for Long Conversations* · 香港大学 ARIN7101 Statistics in Artificial Intelligence · 第 16 组

“它现在用什么数据集？”和“P2 最新的截止日期是哪天？”出现在同一段聊天里，却可能需要读完全不同的消息。本项目研究一个具体问题：能否只根据当前问句、各策略的输入长度和以往答题反馈，学会为每一题选择上下文？

在 60 条留出合成对话上，利用问句特征的 Thompson Sampling（LaplaceCTS，简称 CTS）在稳定和突变场景的平均效用均超过开发集预选的固定策略。在稳定场景，收益主要来自答得更准。在突变场景，收益主要来自用更短的输入取得接近的正确率。[正式主效应](deliverables/m4_experiment_results_20261203/e1/primary_effects.csv) · [正确率与成本分解](deliverables/m4_experiment_results_20261203/e1/effect_decomposition.csv)

直接阅读结果可打开[正式实验报告](deliverables/m4_experiment_results_20261203/M4_Experiment_Results_Report_20261203.docx)。版本化源码和离线图表包见 [GitHub Release](https://github.com/Space-ash/ARIN_7101_Final_Project/releases/tag/v1.0.1)。

## 实验如何工作

1. **生成带版本的项目对话。** 每段对话涉及 6 个项目，每个项目有数据集、语言、评价指标和截止日期四类属性。问题可能用代词指向当前项目，也可能点名较早的项目。独立解析器从当时可见的历史重建最新值、证据消息和旧值，供评分和审计。
2. **给同一道题构造四种上下文。** 短窗最多保留 3 条近期消息，正文预算为 128 个长度单位。长窗按 512 单位截取连续历史。两种 TF-IDF 检索分别使用原始问句和消解项目指代、归一化字段后的问句，各从前 8 个候选中按 256 单位预算装入消息。
3. **根据反馈选策略。** 非上下文 TS 为每个策略维护一个 Beta 后验。CTS 为每个策略拟合逻辑回归，用 Laplace 近似抽样，特征包括截距、显式项目编号和代词 `its`。两者按抽样成功率减输入成本选臂，每轮只用所选臂的答题正误更新。四臂评分表让各策略能在同一段对话上回放。
4. **按整段对话比较。** 每条对话含 300 题。稳定场景的近期题概率始终为 90%，突变场景在第 150 题后从 90% 降至 10%。单题效用为 `U = 答对指示值 − 完整输入长度 / 1024`。长度代理包括指令、格式、所选消息和问题。每种方法先在对话内平均两枚算法种子，再按场景对 30 条对话做配对 bootstrap。[方法原稿](ARIN7101_Methods_CN.md) · [实验设计](docs/EXPERIMENT_DESIGN.md)

## 主要结果

下表均为 **CTS 减去该行参照的平均效用**。正式 E1 使用确定性规则回答器。千问补充实验让真实模型回答另一批 60 条合成对话，两批各有 18,000 题。每项实验分别对两个场景的主比较校正区间。

| 回答器与参照 | 稳定场景 ΔU [区间] | 突变场景 ΔU [区间] |
| --- | --- | --- |
| E1，预选固定策略（稳定为短窗，突变为消解后检索） | +0.04494 [0.03749, 0.05266] | +0.05431 [0.04709, 0.06197] |
| E1，TS（探索性对照） | +0.057 [0.049, 0.065] | +0.142 [0.126, 0.156] |
| 千问，RuleRouter（主比较） | −0.03147 [−0.03466, −0.02826] | −0.02500 [−0.03172, −0.01774] |
| 千问，TS（探索性对照） | +0.051 [0.044, 0.058] | +0.172 [0.158, 0.187] |

两项主比较使用 97.5% 校正区间，TS 对照使用探索性 95% 区间。E1 中，相对预选固定策略，CTS 在稳定场景的正确率高 6.03 个百分点，平均输入增加 15.77 单位。在突变场景，正确率低 0.41 个百分点，平均输入减少 59.82 单位。[E1 与 TS 的直接比较](deliverables/m4_experiment_results_20261203/e1/direct_comparisons.csv) · [千问比较表](deliverables/m4_qwen_experiment_20261204/full_effects.csv)

**问句线索何时有用？** 在原 E1 任务中，所有代词题的最新证据都落在短窗内，所有显式编号题的最新证据都落在短窗外。按问法选短窗或消解后检索的 RuleRouter 在 E1 和千问的两个场景都取得最高平均效用。在另设的均衡任务中，30 条新对话把问法与三种证据位置交叉配平。CTS 比 RuleRouter 正确率高 7.13 个百分点，计入更长输入后，效用差为 +0.01038。该任务中始终使用消解后检索的效用更高（0.36557，CTS 为 0.32137）。[均衡任务设计、分组结果与局限](deliverables/M4_GROUPED_EXPERIMENT_RESULTS_20261206.md)

**增益出现在哪些阶段？** E2 将同一 CTS 的完整问句特征改为常量。完整特征使稳定和突变场景的平均效用分别高 0.055 和 0.193。E3 将对话分半，CTS 相对预选固定策略的效用优势在稳定场景由 0.031 增至 0.059，在突变场景由 0.062 降至 0.047。E2、E3 和统计补充 A1–A7 复用 E1 对话。E4–E7 的灵敏度实验每场景只有 3 条开发对话。结论限于上述合成任务、回答器和成本设定。[E2 消融表](deliverables/m4_experiment_results_20261203/e2/variant_effects.csv) · [E3 阶段表](deliverables/m4_experiment_results_20261203/e3/phase_effects.csv) · [开发实验](docs/EXPERIMENT_RESULTS_DEVELOPMENT_20261126.md)

## 汇报与仓库文件对照

| 汇报部分 | 可查阅的实现和成果 |
| --- | --- |
| M1 · Liu Zhuoyang · 对话与真值 | [主工作本](ARIN7101_Context_Bandit_Release_Notebook.ipynb)的 M1 单元实现生成器和真值审计。[6 条开发对话与 1,800 题审计](deliverables/m1_development_20261109) |
| M2 · He Junchen · 上下文、回答与成本 | 主工作本 M2 单元实现四种策略和共享回答器。[十题逐臂审查与交接表](team_workspace/m2_handoff) · [正式 E1 与千问评分复核](deliverables/M2_RESULTS_REVIEW_20261206.md) |
| M3 · Chan Chun Ki · TS 与 CTS | 主工作本 M3 单元实现选臂、后验更新与回放。[从逐题回放独立重建 420 行对话指标及主区间](deliverables/M3_FORMAL_E1_REVIEW_20261207.md) |
| M4 · Huang Yifan · 实验与统计 | [正式 E1 与 E2/E3、A1–A7](deliverables/m4_experiment_results_20261203/README.md) · [千问实验](deliverables/m4_qwen_experiment_20261204/README.md) · [均衡任务数据表与图](deliverables/m4_grouped_results_20261206/README.md) |
| M5 · Fang Ruiyu · 结果可视化 | [制图入口](scripts/m5_pipeline.py)、[数据源配置](configs/m5_results_20261204.json)与[制图说明](docs/M5_RESULTS_WORKFLOW.md)可重建 4 组正文图、6 组附录图及其来源表。 |

仓库包含精简结果、冻结配置和复核记录。逐题回放及原始回答可从团队的版本化归档下载，校验值见对应结果索引。M3 已独立复核正式 E1，运行登记保留团队记录的 `computed_pending_review` 状态。[原始 E1、补充分析与千问归档](https://github.com/EzzyTheKiddo/ARIN_7101_Final_Project/releases/tag/m4-m5-experiment-archives-20261204) · [正式运行登记](team_workspace/formal_runs.json)

## 离线复现

在仓库根目录使用 Python 3.11 或 3.12。macOS 和 Linux 可按下列命令建立环境，Windows PowerShell 使用 `.\.venv\Scripts\Activate.ps1` 激活。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

从已发布的 E1 与千问结果表复核统计量并生成图表，无需 API 密钥。解读和数据链接位于生成的 `outputs/m5_results/final_figures/index.html`。再次生成时请换用新的 `--render-id`。

```bash
python scripts/m5_pipeline.py --source-run configs/m5_results_20261204.json --render-id final_figures
```

检查工作本结构和 M1–M3 小样本接口，或运行完整离线回归套件：

```bash
python scripts/validate_release.py
python scripts/test_member_handoff.py --member all
python -m unittest discover -s scripts -p 'test_*.py'
```

需要从合成对话开始运行小规模实验，可使用[分阶段运行说明](docs/EXPERIMENT_EXECUTION.md)。复核完整正式归档时使用[正式运行与校验流程](docs/M4_FORMAL_WORKFLOW.md)。[历史参考工作本](reference/README.md)保留了早期实现和来源记录。

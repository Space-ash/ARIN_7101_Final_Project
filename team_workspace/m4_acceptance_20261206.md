# M4 归档版本与验收回执

2026 年 12 月 6 日，M4 登记 M2 已通过的技术复核。复核涉及正式 E1 `m4_e1_formal_20261203_v1` 和千问完整实验 `m4_qwen_full_20261204_v1`。M4 将回执中的归档、清单、四臂数据和冻结版本与原包及运行登记对照，哈希一致。[M2 技术回执](../deliverables/M2_RESULTS_REVIEW_20261206.md) · [M2 交付 PR #20](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/20) · [完整归档下载](https://github.com/EzzyTheKiddo/ARIN_7101_Final_Project/releases/tag/m4-m5-experiment-archives-20261204)

## M2 已复核的版本

| 证据 | 正式 E1 SHA-256 | 千问 SHA-256 |
| --- | --- | --- |
| 原始 ZIP | `dc181664ac9016d0bba5086d4d8e849b5b2a6e1291b1f6528abc0b91738cf0d5` | `58b737f3a9b5973dd1dfced6a9b6725a85b5de46276702ee50c699bdd9fd0302` |
| 原包 `manifest.json` | `f8334a0b11118cf6a693a0f5227413779ae0d5f9dd594b11887178b03fc6ac1d` | `5e239af99c5f7d1cce07522a1ae1d599166d8fcc0bf7429b694ba712d6931c39` |
| 四臂评价表 | `4eca8a40a4e6d5d6f0ec9fba9483b638150081c1a57a469d66225fa8749566be` | `a660ea0971afdfd77ca26fd9780bdd8cadfb729fc78e7d67234e2d6669839fdb` |
| 冻结计划 | `b610ec287bff2931b0168c1a9ee552a6a96b5572c12dc56b148fd929e89a24e4` | `aa550bb5a7970f848cdc8e211d6744c5c2c4d59fa401c8bce66a81813a3ba63d` |

E1 四臂表是运行目录内的 `tables/evaluation_outcomes.csv`，千问四臂表是 `full/analysis/outcomes.csv.gz`。E1 的计划哈希记录在正式登记中，冻结配置 `config/frozen_config.json` 的 SHA-256 为 `4252869027b8954e747476c5d615ac2af7b1aabef3115f28088bd0b70ba3969b`。千问的计划哈希来自 `full/plan.json`，其中 `frozen_e1_plan_sha256` 与 E1 计划哈希一致。两包冻结 Notebook 的 SHA-256 均为 `a8f7d7307827113a066b5701d3c443480e02acf9bb1537f838760fa996d44354`。[E1 结果索引](../deliverables/m4_experiment_results_20261203/result_index.json) · [千问结果索引](../deliverables/m4_qwen_experiment_20261204/result_index.json)

M2 核对了两包分别绑定的 27、32 项文件。每组 72,000 行四臂评价和 252,000 行回放按所选臂对账通过。千问 72,000 个完整运行响应逐条重评，与发布分类一致。M2 也核对了 M5 A4 的分母、F2 的输入长度代理和 A5 的估算费用，建议在 A5 图轴和图注明确估算口径。[M2 复核范围与结论](../deliverables/M2_RESULTS_REVIEW_20261206.md)

## 归档后成员复核

M4 在同步后的主线环境中用只读 `verify` 复核正式 E1，27 项文件、60 条真值审计、420 行对话指标和两个主区间均通过。正式 E1 的运行登记状态为 `computed_pending_review`。M3 的独立统计复核及 M5 的本人确认仍待实际回执，请注明使用的归档哈希、复核范围、复算值，以及发现差异时的运行、表与行键。[正式运行登记](formal_runs.json) · [归档后复核流程](../docs/M4_FORMAL_WORKFLOW.md)

| 负责人 | 待复核内容 | 回复位置 |
| --- | --- | --- |
| M3 | 从正式 E1 原始 `tables/replay.csv` 的 252,000 行独立重建 420 行对话指标。先按算法种子汇总 300 题，再在对话内平均种子 17、37。每场景 30 条对话，stable 比较 LaplaceCTS 与 `recent_short`，abrupt 比较 LaplaceCTS 与 `resolved_tfidf`。回执列两项效用差和 97.5% 校正区间。 | [正式实验 PR #18](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/18) |
| M5 | 三包技术接收及约定范围的复核已通过，图注已更新。本人确认后提交新版包和回执，由 M4 登记实际接收版本与意见。[技术记录](../deliverables/M5_REVIEW_FOLLOWUP_20261206.md) | [制图 PR #19 的原包交接](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/19#issuecomment-7443433395) |

M3 复现发布区间时使用 2,000 次对话配对 bootstrap，随机数生成器为 `np.random.default_rng(2026)`。按 stable CTS、stable TS、abrupt CTS、abrupt TS 的顺序重采样，主比较取 1.25% 和 98.75% 分位数。独立复算结果可再与项目的只读 `verify` 命令交叉核对。[E1 主效应](../deliverables/m4_experiment_results_20261203/e1/primary_effects.csv) · [复算命令](../docs/M4_FORMAL_WORKFLOW.md)

E2/E3 与统计补充原包 `M4_Experiments_Completion_20261203.zip` 的 SHA-256 为 `8fb649631e9114f3b34e8016001fa855090e25bfdb8ca06b9f0dd8dcb3d37790`，其 E1 来源绑定、E2 和 E3 指定表已由 M5 技术复核。如以后另需复算千问，可在解压副本上运行 `python scripts/analyze_m4_qwen.py --run <千问解压目录>/full --workers 1` 离线复算。[归档索引](../deliverables/m4_experiment_results_20261203/result_index.json) · [千问离线复算](../deliverables/m4_qwen_experiment_20261204/README.md#归档与复算)

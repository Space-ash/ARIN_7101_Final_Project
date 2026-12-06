# E1 分组复算与均衡任务结果索引

本目录包含原 E1 的新增分组分析，以及 30 条新对话、9,000 题的均衡离线扩充结果。两者分开保存。另一个并行任务的旧 M5 图表包复核位于 [独立回执](../M4_M5_PACKAGE_REVIEW_20261206.md)，不是本次扩充的验收标准。

- [结果与结论](../M4_GROUPED_EXPERIMENT_RESULTS_20261206.md)
- [实验设计与四项主指标](../M4_BALANCED_GROUPS_DESIGN_20261206.md)
- [原 E1 七方法汇总](e1/tables/summary.csv) · [逐组结果](e1/tables/groups.csv) · [配对区间](e1/tables/contrasts.csv) · [样本支持和缺失组合](e1/tables/support.csv)
- [新任务汇总](balanced/tables/summary.csv) · [六组／十二格结果](balanced/tables/groups.csv) · [配对区间](balanced/tables/contrasts.csv) · [配额](balanced/tables/support.csv)
- [独立真值、窗口、指标和区间复算](independent_extension_review_v2.json)
- [11 项新增测试日志](extension_tests.log) · [种子核验](seed_audit.json)

## 完整逐题归档

[下载新扩充完整 ZIP](https://github.com/EzzyTheKiddo/ARIN_7101_Final_Project/releases/download/m4-balanced-groups-20261206/m4_balanced_groups_20261206_v1.zip)，2,783,878 字节，48 个文件。

SHA-256：`b4e70b07e08e312ae8c94b3b95c530c2404dc13e6d00aa1171a9a1cadcce8489`

归档含 `run/` 完整原始对话、四臂表、回放和冻结代码；`e1_analysis/`、`balanced_analysis/` 含全部分组分析；`figures/`、`audit/`、`scripts/`、`config/` 含图、独立复核、脚本和固定计划。根 `manifest.json` 列出成员文件 SHA-256。新实验 run manifest 为 `7a267545a006a7ab39a2f4b25d752361e2f0a49cf03d1942b907442a230f878a`。

Git 中只保留紧凑结果。`e1/audit/verification.json` 与 `balanced/audit/verification.json` 是完整分析的来源和哈希回执，其中逐题标签表位于完整归档，不要求在此紧凑目录中重复存放。`result_index.json` 则核验本目录实际交付的文件。

复算原 E1 或重新生成新样本时使用 [原正式 E1 ZIP](https://github.com/EzzyTheKiddo/ARIN_7101_Final_Project/releases/download/m4-m5-experiment-archives-20261204/m4_e1_formal_20261203_v1.zip)。原 ZIP SHA-256 为 `dc181664ac9016d0bba5086d4d8e849b5b2a6e1291b1f6528abc0b91738cf0d5`，原 run manifest SHA-256 为 `f8334a0b11118cf6a693a0f5227413779ae0d5f9dd594b11887178b03fc6ac1d`。

## 复现

在包含本 PR 的仓库根目录运行，使用项目 Python 3.12 环境及现有依赖。不需要 API Key。将下方路径改为实际解压位置，每次输出使用新目录；脚本拒绝覆盖已完成的结果。

```powershell
$e1Run = 'D:/path/to/m4_e1_formal_20261203_v1'
$balancedRun = 'D:/path/to/new_archive/run'

# 原 E1 分组复算
python scripts/m4_grouped_metrics.py --source-run $e1Run --output outputs/development/e1_groups_recheck

# 从保存的新实验逐题数据重算四项指标
python scripts/m4_grouped_metrics.py --balanced-run $balancedRun --output outputs/development/balanced_groups_recheck

# 独立实现重建真值、窗口、配额、指标及区间
python scripts/verify_m4_balanced_extension.py --run $balancedRun --analysis outputs/development/balanced_groups_recheck --output outputs/development/balanced_independent_recheck.json

# 重新生成与运行全部新样本，依旧只使用离线回答器
python scripts/run_m4_balanced.py --source-run $e1Run --plan configs/m4_balanced_groups_20261206.json --seed-audit deliverables/m4_grouped_results_20261206/seed_audit.json --output outputs/development/balanced_rerun --workers 4

# 用已验证统计表重画两张分组图
python scripts/render_m4_grouped_results.py --e1-analysis outputs/development/e1_groups_recheck --balanced-analysis outputs/development/balanced_groups_recheck --output outputs/development/grouped_figures_recheck

# 仅运行本次结构与统计测试
$env:PYTHONPATH = 'scripts'
python -m unittest test_m4_balanced_task test_m4_grouped_metrics -v
```

算法种子在对话内部平均，独立样本数为每场景 30 条对话。H/W 必须先汇总各组正确率再取调和平均／最小值，不能平均各对话的 H/W。新增区间为探索性 95%，原 E1 的 97.5% 正式主比较保持原定义。

本次全部为离线计算，零新 LLM 调用。完整归档不含 `.env` 或 API Key，也不包括独立任务的原 M5 材料包。

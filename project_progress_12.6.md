# 项目进度报告｜2026 年 12 月 6 日

**M5 已完成三份原始归档的技术接收、指定范围的逐题复核和图注修订。** 正式 E1 仍登记为 `computed_pending_review`。目前需要 M3 独立提交正式统计回执，M5 本人确认研究解释和贡献，并由 M4 记录新版交接包的实际接收意见。[M5 收尾记录](deliverables/M5_REVIEW_FOLLOWUP_20261206.md) · [正式登记](team_workspace/formal_runs.json)

## PR #23 交付与验证

| 对象 | 本次从原包复现的结果 |
| --- | --- |
| 正式 E1 | 从 60 条对话的公开历史重建 18,000 题真值。将 252,000 行回放与 72,000 行四臂表逐题连接，五项指标最大绝对差为零。重建的 420 行对话指标与发布表一致。 |
| E2/E3 与统计补充 | 核对五个补充运行的 E1 来源绑定。E2 重建 840 行对话指标、2,100 行配对差及 224 行题型选臂比例。E3 重建 840 行阶段指标和 1,800 个累计均值，区间沿用发布值。 |
| 千问 | 按约定核对 ZIP、清单的 32 项文件和冻结来源绑定。逐条重新评分的证据来自此前 M2 的回执。 |

三包核验重新生成的六份 CSV 与 M5 提交的哈希全部一致。四组正文候选图和六组附录图已重建，10 份逐图 CSV 和 8 份支持 CSV 与上一版逐字节一致。F1 现注明每个实验分别校正两个场景，A1/A6 补全固定臂映射，A4 写明每场景每臂 9,000 个响应且排除重试，A5 区分估算费用、含预留的上界和账户账单。M4 此前核过旧包，新版仍待成员确认。[机器核验记录](deliverables/m5_review_followup_20261206/archive_review.json) · [图表变更记录](deliverables/m5_review_followup_20261206/figure_check.json) · [PR #23](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/23)

合并审查运行 245 项回归测试，结果为 `OK (skipped=1)`，跳过项依赖指定的历史 demo 原包。工作本 49 个单元通过结构检查。本轮重建交接 ZIP 并核对清单中 251 个文件，包内 37 项测试通过。打包器已改为按清单复制图表和核验产物，复现文档的生成目录与打包命令已对齐。[复现与打包说明](docs/M5_RESULTS_WORKFLOW.md)

## 均衡实验改变了哪项结论

原 E1 的题面线索与短窗能否覆盖证据完全对应。按短窗、仅长窗、两窗外拆分，RuleRouter 在原有三个窗口组都保持正确率优势。新离线任务让窗口和问法交叉出现，30 条新对话共 9,000 题，六组各 1,500 题。两套任务的分组定义和样本分布均有变化。[实验设计](deliverables/M4_BALANCED_GROUPS_DESIGN_20261206.md) · [结果报告](deliverables/M4_GROUPED_EXPERIMENT_RESULTS_20261206.md)

| 均衡任务上的方法 | 总体正确率 | 计入输入成本的平均效用 | 六组正确率调和平均 | 最弱组正确率 |
| --- | ---: | ---: | ---: | ---: |
| LaplaceCTS | 53.34% | 0.32137 | 51.80% | 41.13% |
| RuleRouter | 46.21% | 0.31099 | 0.00% | 0.00% |

RuleRouter 在两个短窗覆盖不到的代词组上均未答对。LaplaceCTS 在这六组中的三组取得较高正确率，总体高 7.13 个百分点，探索性 95% 配对区间为 [6.57, 7.68] 个百分点。额外的输入成本将平均效用优势缩小至 0.01038。用同批四臂表作事后描述性比较，始终选 `resolved_tfidf` 的正确率为 59.21%、效用为 0.36557，均高于 LaplaceCTS。现有证据支持其在该合成任务上优于 RuleRouter，自适应学习相对固定检索的独立收益仍待验证。此次扩充使用冻结的离线回答器，新增模型调用为零。[逐组结果及区间](deliverables/m4_grouped_results_20261206/README.md) · [固定臂比较](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/22)

## M4 对既有 M5 图表的复核

M4 对照旧图包的 10 张 PNG 和源表，独立重建 70 行 E2 区间、60 行阶段区间、1,800 个累计点和 32 个选臂比例，未发现阻断问题。M5 已在 PR #23 中落实 F1、A1/A6 和 A5 的修订。[M4 图表回执](deliverables/M4_M5_PACKAGE_REVIEW_20261206.md) · [M2 图注回执](deliverables/M2_RESULTS_REVIEW_20261206.md)

## 12 月 6 日 M2 复核

- 正式 E1 和千问各有 72,000 行四臂数据、252,000 行回放。原始 ZIP、四臂表和配置版本均已核对，回放逐行与所选臂的五项评价指标一致。[接收版本与校验和](deliverables/M2_RESULTS_REVIEW_20261206.md) · [原始 ZIP 发布页](https://github.com/EzzyTheKiddo/ARIN_7101_Final_Project/releases/tag/m4-m5-experiment-archives-20261204)
- 千问重新评分得到正确 40,072、过期 5,125、UNKNOWN 18,016、其他错误 8,787。A4 图按每场景每臂 9,000 个响应计算比例，与复算一致。F2 的横轴使用输入长度代理。A5 的累计费用估算为 ¥7.2994894，含用量未知的预留后账本上界为 ¥7.3187662，新版图轴和图注已注明两者的估算口径。[评分和图注回执](deliverables/M2_RESULTS_REVIEW_20261206.md)

## 12 月 4 日图表与补分析判断

- **正文候选**共四组，分别回答主效应有多大、七种方法如何取舍准确率与成本、效用增益来自哪里、查询特征有何作用。主效应图分别标出 E1 的预选固定臂和千问的 RuleRouter 参照。六组附录图覆盖阶段效应、分题型选臂、千问路由、回答分类、API 费用及 E1 累计效用。[选图方案与逐图源表](deliverables/M5_RESULTS_HANDOFF_20261204.md)
- **当前图注已有足够证据，无需新增 API 调用。** 千问 abrupt 场景后半段的效用差只支持描述均值。若要判断该阶段的差异是否显著，需从现有千问原包提取对话级阶段指标，再计算配对区间。[补分析判断](deliverables/M5_RESULTS_HANDOFF_20261204.md) · [复现说明](docs/M5_RESULTS_WORKFLOW.md)

## 两组实验各自回答什么问题

两组实验都比较七种方法，每组有 60 条对话，stable 和 abrupt 各 30 条，每条含 300 题。下表的效用差为 LaplaceCTS 减去该行参照。每个场景先在对话内平均两枚算法种子，再对 30 条对话的配对差重采样。区间在各自实验内对两项主比较作了校正。[E1 主效应表](deliverables/m4_experiment_results_20261203/e1/primary_effects.csv) · [千问配对效应表](deliverables/m4_qwen_experiment_20261204/full_effects.csv)

| 实验 | 场景 | 预先指定的参照 | 平均效用差 | 97.5% 校正区间 |
| --- | --- | --- | ---: | --- |
| 正式 E1，规则回答器 | stable | `recent_short` | +0.04494 | [0.03749, 0.05266] |
| 正式 E1，规则回答器 | abrupt | `resolved_tfidf` | +0.05431 | [0.04709, 0.06197] |
| 千问补充实验 | stable | RuleRouter | −0.03147 | [−0.03466, −0.02826] |
| 千问补充实验 | abrupt | RuleRouter | −0.02500 | [−0.03172, −0.01774] |

E1 中，LaplaceCTS 相对预选固定臂的收益，在 stable 主要来自正确率提高，在 abrupt 主要来自输入缩短。RuleRouter 在两组实验的两个场景中平均效用均居首。千问实验使用另一批对话种子，回答器也发生了变化，因此无法从两组差值单独估计更换回答器的影响。千问完整阶段取得 72,000 个四臂响应，含 3 次重试共调用 72,003 次。加上 200 次试跑，按已知用量估算共 ¥7.29949，实际费用以账户账单为准。[E1 效用分解](deliverables/m4_experiment_results_20261203/e1/effect_decomposition.csv) · [千问运行与用量](deliverables/m4_qwen_experiment_20261204/README.md)

E2 特征消融、E3 阶段与题型分析、A1–A7 统计补充复用了正式 E1 的 60 条对话，属于探索性分析。E0、E4–E7 仍来自每场景 3 条对话的开发实验。M4 已在相同代码、种子和四臂结果下复现历史 E2 的环境差异，默认 CTS 有 280 个逐题选臂不同。报告和图注应注明使用的归档与环境。[正式及探索性结果索引](deliverables/m4_experiment_results_20261203/README.md) · [历史 E2 对账](deliverables/m4_experiment_results_20261203/verification/m4_historical_development_verification_20261203.json)

## M1–M5 进度与下一步

| 成员 | 已完成及依据 | 下一项可交付工作 |
| --- | --- | --- |
| **M1 · 对话与真值** | 已归档 6 条开发对话、1,800 题真值与分布，完成与 M2 的十题联审。本轮均衡样本的真值和窗口标签另由 M4 技术核验。正式 E1 与千问实验分别使用两批新对话。[M1 原包](deliverables/m1_development_20261109) · [技术接收记录](deliverables/M4_M1_acceptance_20261130.json) | 与 M2/M4 对齐接收的生成器与数据版本，记录验收回执。给 M5 确认一个可用于背景页的近期题或历史题，附公开前缀、真值及证据位置。 |
| **M2 · 四臂策略与评价** | 开发十题联审已完成。两份正式及补充原包的配置、四臂网格与回放已核对，千问 72,000 条响应评分、A4 分母和 A5 费用已对账。[M2 回执](deliverables/M2_RESULTS_REVIEW_20261206.md) | M4 已登记两套版本，M5 已落实 A4/A5 标注。跟进 M3 对四臂表和冻结配置的版本确认。 |
| **M3 · 回放与统计** | 已独立确认历史 demo 的 50,400 行回放与 84 行对话指标。正式 E1 已发布 420 行对话指标及主效应，M2 已核对原包四臂与所选臂回连。[历史复核](deliverables/m4_formal_preparation_20261126/statistics_review.json) · [正式对话指标](deliverables/m4_experiment_results_20261203/e1/episode_metrics.csv) | 对照 M2 回执确认 E1 四臂表和配置版本。独立从原始回放重建 420 行对话指标及两个 97.5% 校正区间，向 M4 回执。与 M5 核对 F1 的参照与区间、A1 千问阶段仅有描述性均值的标注。 |
| **M4 · 正式运行与交接** | E1 已冻结、运行并归档。E2/E3、A1–A7 和千问补充已交付，M2 的归档与冻结版本已登记；新增均衡实验及旧图包的独立复核均已交付。[运行流程](docs/M4_FORMAL_WORKFLOW.md) · [完整归档发布页](https://github.com/EzzyTheKiddo/ARIN_7101_Final_Project/releases/tag/m4-m5-experiment-archives-20261204) | 接收 M5 本人确认的回执及新版包，记录所核版本与实际意见。取得 M3 独立统计回执后，按流程更新正式验收状态。 |
| **M5 · 可视化与汇报** | 三包技术复核完成，10 组候选图已修订并提供复核包的重建入口。[新版交接](deliverables/M5_REVIEW_FOLLOWUP_20261206.md) · [图表交接](deliverables/M5_RESULTS_HANDOFF_20261204.md) · [M2 图注回执](deliverables/M2_RESULTS_REVIEW_20261206.md) | Fang Ruiyu 确认图型、统计解释及本人贡献，向 M4 提交新版包和回执并记录接收意见。确定展示用图，完成幻灯片、视频和 AI 辅助说明。[M4 最新交接范围](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/19#issuecomment-7443433395) |

## 12 月 6 日合并复核

- 对照本地 E1、千问原包检查 M2 登记的 ZIP、清单、四臂表和冻结版本，分别校验清单内 27、32 个文件。M5 图表包的 153 项文件哈希与清单一致。[版本和回执](team_workspace/m4_acceptance_20261206.md)
- 按正式 E1 原包重算分组汇总、逐组表、对照和样本支持表，均与交付表一致。对新均衡归档独立重建 9,000 题的真值和窗口，按对话配对重采样 10,000 次，四项指标及区间与发布值最大绝对差为 1.11 × 10⁻¹⁶。[扩充归档与复现入口](deliverables/m4_grouped_results_20261206/README.md)

本次合并版本运行 232 项回归测试，结果为 `OK (skipped=1)`。跳过项依赖指定的历史 demo 原包。工作本的 49 个单元通过结构检查。

## 实验结果审查记录（PR #18）

- 已逐文件核对 E1 及补充分析索引中的 61 项 SHA-256，以及千问索引中的 17 项。正式登记先记录 `started`，再记录 `computed_pending_review`，对应同一运行。当前工作流将成员验收安排在归档后，12 月 3 日报告里的启动前清单是当时的记录。[E1 索引](deliverables/m4_experiment_results_20261203/result_index.json) · [千问索引](deliverables/m4_qwen_experiment_20261204/result_index.json)
- 已从两份各 420 行的对话指标表独立重算上表四项效用差和校正区间，并核对七种方法的平均效用排序。完整逐题归档按项目约定另行共享；本次复核从 Git 内的对话表开始，逐题数据仍以成员取得 ZIP 后的核验和回执为准。[E1 对话表](deliverables/m4_experiment_results_20261203/e1/episode_metrics.csv) · [千问对话表](deliverables/m4_qwen_experiment_20261204/full_dialogues.csv)
- 工作本 49 个单元通过结构检查，M1–M5 均无占位接口。M1–M3 的小样本接口自检全部通过。离线回归记录为 `Ran 197 tests`、`OK (skipped=1)`。跳过的是依赖 11 月 23 日指定 demo 原始归档的测试类。


## 制图审查记录（PR #19）

通过统一命令行入口重新导出 10 个 PNG、10 个 SVG、10 份逐图 CSV 和 8 份支持 CSV，逐项核对输出清单中的 135 个文件哈希和 HTML 总览链接。仓库发布源表、脚本和配置，图表可按复现说明在本地生成。[复现说明](docs/M5_RESULTS_WORKFLOW.md)

全量回归报告为 `Ran 221 tests`、`OK (skipped=1)`，跳过的是依赖指定历史 demo 原包的测试类。工作本 49 个单元通过结构检查。审查中补齐了历史制图导出包缺少的两个模块，并单独验证了导出副本可启动命令行；同时修正了文档中的本机路径和选图表排版。

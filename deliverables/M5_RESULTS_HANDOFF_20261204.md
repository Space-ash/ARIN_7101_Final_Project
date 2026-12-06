# M5 选图、补分析与技术交接回执

负责人：Fang Ruiyu。日期：2026-12-04。接收方：M4、M3 及全组。

2026-12-06 更新：三包技术接收、指定范围逐题复核和图注修订已完成，最新证据与待成员确认事项见 [M5 收尾记录](M5_REVIEW_FOLLOWUP_20261206.md)。下面保留 12 月 4 日的选图方案及当时验收状态；“尚未收到 ZIP”等历史表述不代表当前进度。

本回执回应 [M4 实验更新](m4_m5_experiment_handoff_20261204/M5_experiment_update.md)。代码、测试和文字由 Codex 协助完成，供本人及组员复核；没有代填成员验收或发送外部消息。

## 选图方案

正文围绕三个问题：CTS 相对预设参照的效用差、准确率与输入成本的取舍，以及查询特征的作用。保留四组正文候选图，过程、选臂和 API 诊断放入附录。最终正文若受篇幅限制，可将 F2 与 F3 合并为同一图组，或把 F3 移到附录；两者分别保留七方法全貌与效用来源，不能用其中一项替代另一项的结论。

F1 将两个实验放在同一图组，但明确分面、参照和各自的检验族。阶段图与消融图不合并，因为千问阶段表没有区间，E2 则是正式来源对话上的探索性消融。选臂与回答状态也分开，以免把选择比例和回答正确率混为一谈。

| 图名与位置 | 问题与拟支持的一句话 | 源表、对照与过滤 | 坐标、单位、样本与区间 |
|---|---|---|---|
| F1_primary_effects / 正文 | CTS 对各实验预设主参照的效用差是多少？<br>正式 E1 对预选固定臂的效用差为正；千问对 RuleRouter 的效用差为负。 | [E1/e1/primary_effects.csv](m4_experiment_results_20261203/e1/primary_effects.csv)<br>[Qwen/full_effects.csv](m4_qwen_experiment_20261204/full_effects.csv)<br>E1: CTS versus preselected fixed arm; Qwen: primary=true (CTS versus RuleRouter, utility) | x: paired utility difference; y: scenario and explicit reference<br>每组每场景 30 条独立对话；97.5% percentile interval per contrast; two-scenario family separately within each study |
| F2_accuracy_cost / 正文 | 七种方法在准确率与输入成本之间如何取舍？<br>两组实验的两个场景中，RuleRouter 的平均效用均最高；准确率和成本仍须分开观察。 | [E1/e1/episode_metrics.csv](m4_experiment_results_20261203/e1/episode_metrics.csv)<br>[E1/e1/method_summary.csv](m4_experiment_results_20261203/e1/method_summary.csv)<br>[Qwen/full_dialogues.csv](m4_qwen_experiment_20261204/full_dialogues.csv)<br>[Qwen/full_methods.csv](m4_qwen_experiment_20261204/full_methods.csv)<br>All seven methods, separate study/scenario panels; means recomputed from dialogue tables | x: complete-input length proxy; y: accuracy (%)<br>每组每场景 30 条独立对话；Descriptive means; no intervals |
| F3_decomposition / 正文 | CTS 对固定臂的效用差由准确率和长度成本怎样构成？<br>效用差同时包含准确率收益与长度成本变化，不能只用准确率解释。 | [E1/e1/episode_metrics.csv](m4_experiment_results_20261203/e1/episode_metrics.csv)<br>[E1/e1/primary_effects.csv](m4_experiment_results_20261203/e1/primary_effects.csv)<br>[Qwen/full_dialogues.csv](m4_qwen_experiment_20261204/full_dialogues.csv)<br>[Qwen/full_effects.csv](m4_qwen_experiment_20261204/full_effects.csv)<br>CTS minus development-preselected fixed arm, within each study/scenario | x: study/scenario; y: contribution in utility units<br>每组每场景 30 条独立对话；95% percentile interval on total only; unadjusted E1 and exploratory Qwen fixed contrasts |
| F4_E2_ablation / 正文 | 保留查询特征相对于常量特征改变了哪些指标？<br>完整特征提高 CTS 的平均效用，同时改变准确率、成本、覆盖率和旧值率。 | [E1/e2/episode_metrics.csv](m4_experiment_results_20261203/e2/episode_metrics.csv)<br>[E1/e2/variant_dialogue_differences.csv](m4_experiment_results_20261203/e2/variant_dialogue_differences.csv)<br>[E1/e2/variant_effects.csv](m4_experiment_results_20261203/e2/variant_effects.csv)<br>method=LaplaceCTS; variant=constant_features; direction=default_minus_variant | x: full minus constant; y: scenario; separate axis for each metric<br>每组每场景 30 条独立对话；Published exploratory 95% paired-dialogue intervals; means and paired values checked |
| A1_phase_effects / 附录 | 整体差异是否掩盖了前后半段的变化？<br>阶段差异随场景和参照变化；千问 abrupt 后半段对 RuleRouter 的正均值不代表全程优势。 | [E1/e3/phase_effects.csv](m4_experiment_results_20261203/e3/phase_effects.csv)<br>[E1/e3/phase_summary.csv](m4_experiment_results_20261203/e3/phase_summary.csv)<br>[Qwen/full_phases.csv](m4_qwen_experiment_20261204/full_phases.csv)<br>CTS minus fixed/RuleRouter; utility; pre=t0..149, post=t150..299 | x: mean utility difference; y: phase<br>每组每场景 30 条独立对话；E1: published exploratory 95%; Qwen: descriptive means, no supplied intervals |
| A2_E2_query_selection / 附录 | 完整与常量特征下，CTS 对不同题型选择哪些上下文？<br>按题型拆分的选臂比例补充解释特征消融，但不能独立证明收益机制。 | [E1/e2/default_arm_choice_by_query_summary.csv](m4_experiment_results_20261203/e2/default_arm_choice_by_query_summary.csv)<br>[E1/e2/constant_features_arm_choice_by_query_summary.csv](m4_experiment_results_20261203/e2/constant_features_arm_choice_by_query_summary.csv)<br>method=LaplaceCTS; both scenarios, both question types, four arms, two variants | x: conditional arm share (%); y: feature setting<br>每组每场景 30 条独立对话；Descriptive dialogue-weighted shares; no intervals |
| A3_Qwen_routing / 附录 | 真实 API 回答器下，三种选择器在各阶段如何分配上下文？<br>TS、CTS 和 RuleRouter 的选臂分布不同，比例变化须结合效用结果解释。 | [Qwen/full_routing.csv](m4_qwen_experiment_20261204/full_routing.csv)<br>TS, LaplaceCTS, RuleRouter; four arms; pre/post; omitted zero-count arms restored after group validation | x: arm share (%); y: method<br>每组每场景 30 条独立对话；Descriptive replay counts; no intervals |
| A4_Qwen_answer_status / 附录 | 四个上下文臂各自产生哪些评分结果？<br>API 传输成功不代表答案正确，未知与旧值回答仍占一部分。 | [Qwen/full_answer_status.csv](m4_qwen_experiment_20261204/full_answer_status.csv)<br>[Qwen/full_methods.csv](m4_qwen_experiment_20261204/full_methods.csv)<br>[Qwen/full_summary.json](m4_qwen_experiment_20261204/full_summary.json)<br>All four arms; correct/outdated/unknown/other; both scenarios | x: response proportion (%); y: context arm<br>每组每场景 30 条独立对话；Descriptive response counts; no intervals |
| A5_Qwen_API_cost / 附录 | 试点问题和整批实验实际记录了多少 API 使用费用？<br>API token/人民币成本与优化目标中的输入长度代理是不同量。 | [Qwen/pilot_question_cost.csv](m4_qwen_experiment_20261204/pilot_question_cost.csv)<br>[Qwen/full_execution_summary.json](m4_qwen_experiment_20261204/full_execution_summary.json)<br>All 50 pilot questions, each four arms; recorded full-plus-pilot known/upper totals | left: pilot scenario and CNY per four-arm question; right: recorded total CNY<br>试点每场景 2 条对话、25 题；完整千问每场景 30 条对话；Descriptive observations and accounting upper bound, not a confidence interval |
| A6_E1_cumulative / 附录 | CTS 对各参照的累计效用差如何随题序变化？<br>累计曲线展示过程差异；对固定臂的累计差不是理论 regret。 | [E1/e3/cumulative_effects.csv](m4_experiment_results_20261203/e3/cumulative_effects.csv)<br>[E1/e1/episode_metrics.csv](m4_experiment_results_20261203/e1/episode_metrics.csv)<br>All 300 question positions; CTS minus fixed, TS and RuleRouter; both scenarios | x: completed questions (1..300); y: cumulative paired utility difference<br>每组每场景 30 条独立对话；Published exploratory pointwise 95% bands; not simultaneous bands |

## 补充需求结论

| 结论 | 证据缺口与优先级 | 后续处理 |
|---|---|---|
| 现有结果足够（本次交付） | 主比较、七方法取舍、效用分解、特征消融及描述性附录均有明确源表 | 不申请新实验或 API 调用。每图附 PNG、SVG、原发布精度 CSV、图注和来源哈希。 |
| 需补现有归档分析（仅在扩展论断时） | 如果要写“千问 abrupt 后半段显著优于 RuleRouter”，目前只有均值，证据不足；本次不作此论断 | 收到现有千问 ZIP 后，按场景/阶段/seed/method 导出对话级指标，先平均算法种子，再计算 CTS−RuleRouter 配对差及探索性区间。无需新增 API 调用。优先级低于完整归档和研究复核。 |
| 新实验不列入本轮任务 | 两组种子和回答机制同时不同，不能据此识别回答器的因果效果，也不支持跨模型普遍结论 | 报告保留边界。若全组以后要提出此类结论，先明确匹配题集和对照，再单独决定规模与预算；本轮不预留或消耗费用。 |

## 来源和统计口径

- E1：`m4_e1_formal_20261203_v1`，60 条对话，原始归档 manifest 哈希 `f8334a0b11118cf6a693a0f5227413779ae0d5f9dd594b11887178b03fc6ac1d`；状态仍为 `computed_pending_review`。
- 千问：`m4_qwen_full_20261204_v1`，另 60 条对话，模型 `qwen3.7-flash-2026-07-15`。正式计划与 E1 配置绑定，主比较改为预先指定的 CTS−RuleRouter。
- E1 预选固定臂为 stable 的 `recent_short` 和 abrupt 的 `resolved_tfidf`。F1 对两个实验分别使用两个场景的 97.5% 区间；其余图按各自图注明确使用 95% 探索性区间或描述性均值。
- 每场景独立样本数为 30，不能把 300 道题或两个算法种子当作额外独立样本。千问费用图的试点只有每场景 2 条对话，其 25 道题不作为独立对话。
- E2/E3 沿用正式 E1 对话，只作探索性解释；E4–E7 保留 n=3 的历史开发来源。本轮没有把旧开发表替换成正式数据，也没有补跑 E4–E7。

两份索引绑定的 78 个文件及两个索引哈希已核对。对话/方法完整网格、效用公式、等权均值、E1 和 E2 配对差、阶段聚合、选臂分母、回答分类分母和累计末点均通过检查。从对话表独立复算 E1 主次与直接比较区间，以及千问全部已发布区间。千问十位有效数字的发布精度使用有限舍入容差。

E2/E3 区间与题型选臂比例沿用已发布值，未独立重建原始逐题轨迹。本地项目中未找到本批三个完整 ZIP；这里的技术检查不等于正式原包、真值或模型评分验收。需要时请 M4 交付原始索引列出的三个包并由接收成员记录实际校验与复核结果。

## 验证与修正

在项目 Python 环境中运行：

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m unittest discover -s scripts -p "test_m5*.py"
& .\.venv\Scripts\python.exe -X utf8 scripts/validate_release.py
```

2026-12-04 实际结果：99 项 M5 测试通过，其中本轮新增 24 项；49 个 Notebook 单元通过结构、语法及清输出检查，M1–M5 未实现接口均为 0。结构检查不能代替算法或研究验收。新增测试包括在重新计算文件哈希之后仍拒绝缺失对话/方法、错误均值和区间、种子混用、消融方向错误、缺失选臂分组；也检查导出表、图片坐标、输出哈希、便携配置、链接和禁止覆盖。

初次适配把 `selected_features_verified` 当成布尔值，验证随即失败。核对 M4 生成代码后，确认它表示逐轨迹检查的题数，已改为必须等于 300。图像检查调整了七方法散点标签和阶段图图例位置，避免遮挡相近结果。以上修正均在 M5 层完成，未改写源表。

历史 E2 差异现已有 M4 的[运行环境对账记录](m4_experiment_results_20261203/verification/m4_historical_development_verification_20261203.json)。这份记录属于上游证据，本轮未将其改写为 M5 已独立验收历史 ZIP；此前日期的 M5 记录继续保留。

## 交付入口与待复核事项

- [运行和复现说明](../docs/M5_RESULTS_WORKFLOW.md)
- [本地 HTML 图表总览](../outputs/m5_results/m5_results_20261204/index.html)
- [完整解释报告](../outputs/m5_results/m5_results_20261204/reports/figure_interpretations.md)
- [来源、制图代码和输出哈希](../outputs/m5_results/m5_results_20261204/reports/figure_manifest.json)

输出目录被 Git 忽略，其他成员可以按运行说明从已提交源表重建。两份精简来源和实际代码副本随本地生成目录保存。Notebook 和正式运行登记在本轮保持原字节。

- [x] M5 代码接入、选图方案、图注、结果解释和补分析判断已整理。
- [x] 机器验证和输出结构检查通过，原始数据来源与测试临时副本分开。
- [ ] Fang Ruiyu 复核图型、统计口径、研究解释和本人贡献。
- [ ] M3/M4 复核主比较、区间、成本单位及阶段解释，并留下真实回执。
- [ ] 本批完整归档的本地接收与逐题独立验收。
- [ ] slides、视频及最终小组提交。

## 文字审阅记录

按 academic-humanizer 先核对论断与源表，再修订措辞：将“CTS 更好”限定为具体参照与指标；保留对 RuleRouter 的负向结果；把千问后半段结果写为无区间的观察均值；把人民币费用上界与置信区间分开。没有改变数值或引用，也没有将机器检查写为本人研究复核。代码、测试与文字初稿由 Codex 按用户要求协助生成，最终贡献及 AI 辅助说明由本人按课程要求确认。

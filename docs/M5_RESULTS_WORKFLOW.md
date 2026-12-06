# M5：正式 E1 与千问结果的读取、制图和核验

负责人：Fang Ruiyu。最近更新：2026-12-06。

本流程接入 M4 最新两份精简结果包，生成 4 组正文候选图和 6 组附录图。正式 E1 使用每场景 30 条独立对话；千问补充实验另用每场景 30 条对话。E2/E3 使用正式 E1 的对话作探索性分析，E4–E7 仍属于旧开发材料。

## 查看结果

- [HTML 图表与解释总览](../outputs/m5_results/m5_closeout_20261206/index.html)
- [Markdown 结果解释](../outputs/m5_results/m5_closeout_20261206/reports/figure_interpretations.md)
- [逐图图注与取数记录](../outputs/m5_results/m5_closeout_20261206/reports/captions.md)
- [来源、代码版本与输出哈希](../outputs/m5_results/m5_closeout_20261206/reports/figure_manifest.json)
- [本轮收尾与归档复核回执](../deliverables/M5_REVIEW_FOLLOWUP_20261206.md)
- [原选图方案](../deliverables/M5_RESULTS_HANDOFF_20261204.md)

`outputs` 被 Git 忽略，因此上述本地结果链接需要先运行生成命令才能打开。此次交付含 10 个 PNG、10 个 SVG、10 份逐图 CSV、8 份支持 CSV、解释报告、图注和索引。`sources/` 另保存已绑定源文件的副本，便于离线复核。CSV 保留源表已发布精度；千问发布 CSV 只有十位有效数字，不能从中恢复导出前的精度。

## 在 VS Code 运行

在项目根目录使用现有环境。以下命令只读取已有结果和制图，不重新运行实验或调用 API。

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m unittest discover -s scripts -p "test_m5*.py"
& .\.venv\Scripts\python.exe -X utf8 scripts/validate_release.py

& .\.venv\Scripts\python.exe -X utf8 scripts/m5_pipeline.py --source-run configs/m5_results_20261204.json --render-id m5_closeout_check
```

最后一条命令生成 `outputs/m5_results/m5_closeout_check/index.html`。当前交付使用 `m5_closeout_20261206`；自行复现时使用尚不存在的 `render-id`。程序拒绝覆盖已有交付。检查和生成是两个步骤，单跑测试不会在项目输出区产生正式图表。

Notebook 的 M5 检查单元仍保留开发来源作为默认值。查看当前正式结果时，将 `M5_SOURCE_RUN` 设置为 `_m5_root / "configs/m5_results_20261204.json"`，填写新的 `M5_RENDER_ID` 并打开 `M5_RENDER`。运行后恢复开关并清空输出。无需修改或运行 M1–M4 单元。

原有 Notebook 三个 M5 接口继续使用。可在交互会话把输入设为 `configs/m5_results_20261204.json`，传入同一组 `load_verified_run`、`build_figures`、`export_visual_evidence`。本轮未修改 Notebook 文件或上游冻结绑定。

```python
from scripts.m5_pipeline import load_verified_run, build_figures, export_visual_evidence
import matplotlib.pyplot as plt

source = "configs/m5_results_20261204.json"
results = load_verified_run(source)
figures, tables = build_figures(results, results["config"])
try:
    output = export_visual_evidence(figures, tables, source, "m5_results_notebook")
finally:
    for figure in figures.values():
        plt.close(figure)
```

## 输入与检查边界

配置固定两份 `result_index.json` 的 SHA-256；路径相对于配置文件解析，没有自动选最新目录。读取器检查索引绑定的全部 78 个文件。规范化 manifest 与原始归档 manifest 的哈希分别记录，不将它们当作同一文件。

读取器检查两个实验的配置、预选参照、正式计划、E2/E3 的原始来源绑定、不同的对话种子，以及七方法完整网格。效用公式为 `y - 0.5 * cost / 512`。对话表已平均算法种子，之后按对话等权平均，不能以 18,000 道题或两倍算法种子作为独立样本量。

从对话级数据独立复算的区间包括 E1 主比较、TS 对固定臂、CTS 对 TS/RuleRouter，以及千问全部发布效应。主比较的 97.5% 区间分别对应每个实验内的两个场景；其余指定比较使用 95% 区间。千问 CSV 的十位有效数字带来舍入误差，数值校验按指标使用有限容差。

E2/E3 的区间沿用发布值。可由精简表检查的配对差、均值、阶段汇总、选臂分母和累计末点均作交叉核对；没有声称独立重建原始逐题数据。千问阶段表没有区间，图中只画均值。选臂稀疏表先检查完整分组与每组 9,000 次选择，再补零计数臂，不能把缺失整组数据补成零。

四臂回答分类采用正确、旧值、UNKNOWN、其他错误，每场景每臂分母为 9,000 个响应，两场景四臂共 72,000；3 次额外重试不进入分母。输入长度代理、API token、延迟和 CNY 分开报告。A5 按记录的 token 用量和实验单价估算，最终费用以账户账单为准。费用预留上界不作置信区间解释。

## 复现与交接

生成目录包含固定索引、源文件副本、便携配置、实际使用代码副本、运行环境和所有输出哈希。可把 `--source-run` 改为某次输出的 `config/source_selection.json` 再次读取同一来源，并使用新的输出 ID。导出时会重新加载来源、逐表比对绘图数据，拒绝被改写的数据和重复输出目录。

本轮交付是混合来源的可视化集合，使用 `outputs/m5_results/`，不是新 formal 运行，也不在正式尝试登记中追加记录。旧开发/demo 入口保持可用，详见 [2026-12-02 历史流程](M5_COMPLETE_WORKFLOW.md)。

2026-12-06 已从 M4 公布的 Release 接收三个原始 ZIP，并完成指定范围的技术复核。机器记录见 [archive_review.json](../deliverables/m5_review_followup_20261206/archive_review.json)。精简读取器的 `raw_trajectories_verified=false` 仍准确表示该读取器自身的范围；原始包检查是下述独立步骤，不能把两个检查入口混写为同一项。

## 独立复核三个原始包

下载地址和 SHA-256 固定在 `configs/m5_archive_review_20261206.json`。当前本地包位于 `outputs/m5_closeout_20261206/incoming/`。其他成员可按以下命令下载原包；已存在的文件不重复下载，后续核验器会拒绝哈希不符的文件。

```powershell
$archiveDir = Join-Path (Get-Location) 'outputs\m5_closeout_20261206\incoming'
New-Item -ItemType Directory -Force -Path $archiveDir | Out-Null
$archiveSpec = Get-Content -Raw configs/m5_archive_review_20261206.json | ConvertFrom-Json
foreach ($entry in $archiveSpec.archives.PSObject.Properties) {
    $packagePath = Join-Path $archiveDir $entry.Value.name
    if (-not (Test-Path -LiteralPath $packagePath)) {
        Invoke-WebRequest -Uri $entry.Value.download_url -OutFile $packagePath
    }
}
& .\.venv\Scripts\python.exe -X utf8 scripts/m5_archive_review.py --archives-dir $archiveDir --output-dir outputs/m5_closeout_20261206/raw_review_check
```

输出目录必须是新目录。脚本只读 ZIP，不执行归档代码：核对 ZIP/成员哈希、E1 公开历史真值、四臂与所选臂、对话均值、E2 选臂比例和配对差、E3 阶段与累计均值，以及补充包来源。千问本轮只作接收、哈希及冻结来源绑定检查。M3 正式统计验收、四臂算法重新执行和千问原始响应重评分不属于该脚本的结论。

## 打包本轮交接材料

```powershell
& .\.venv\Scripts\python.exe -X utf8 scripts/package_m5_review.py --figures-dir outputs/m5_results/m5_closeout_20261206 --archive-review-dir outputs/m5_closeout_20261206/raw_review --output-dir outputs/archives/M5_review_followup_20261206
```

程序先检查图表与复核证据哈希，再生成同名文件夹、ZIP 和 `.zip.sha256`，拒绝覆盖。更换输入或重新打包时使用新输出名。包内保留图表、支持表、代码、配置、复核记录和复现说明；三份原始 ZIP 通过固定下载地址交付，不重复塞入图表包。

M4 对 12 月 4 日旧包的技术复核已通过；新版本的成员确认仍按真实回执记录。Fang Ruiyu 的个人理解、贡献确认及组员签收待本人完成。代码、测试和文字由 Codex 协助，报告按 academic-humanizer 要求审阅并保留 AI 辅助说明。slides 和视频留待后续。

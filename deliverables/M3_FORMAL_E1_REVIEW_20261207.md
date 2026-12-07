# M3 正式 E1 独立统计复核回执

复核通过。使用 M4 发布的正式运行 `m4_e1_formal_20261203_v1`，与 M2/M4 登记版本一致。

| 核验对象 | SHA-256 |
| --- | --- |
| 原始 ZIP | `dc181664ac9016d0bba5086d4d8e849b5b2a6e1291b1f6528abc0b91738cf0d5` |
| 归档 manifest | `f8334a0b11118cf6a693a0f5227413779ae0d5f9dd594b11887178b03fc6ac1d` |
| 四臂评价表 | `4eca8a40a4e6d5d6f0ec9fba9483b638150081c1a57a469d66225fa8749566be` |
| 冻结配置 | `4252869027b8954e747476c5d615ac2af7b1aabef3115f28088bd0b70ba3969b` |
| 冻结计划 | `b610ec287bff2931b0168c1a9ee552a6a96b5572c12dc56b148fd929e89a24e4` |

- 清单中 27 项文件均通过哈希核对。72,000 行四臂评价与 252,000 行回放的所选臂反馈对账通过。正确率、成本、效用、覆盖率、过时率的最大绝对差均为 0。
- 对每条对话、每种方法和每个算法种子分别汇总 300 题，再在同一对话内平均种子 17 和 37。独立重建的 420 行对话指标与发布表逐键完全一致。
- 每场景 30 条独立对话。使用同一个 RNG（2026），按 stable CTS、stable TS、abrupt CTS、abrupt TS 顺序各做 2,000 次对话配对 bootstrap。主比较取 1.25% 和 98.75% 分位数。

| 场景 | 主比较 | 平均效用差 | 97.5% 校正区间 |
| --- | --- | ---: | --- |
| stable | LaplaceCTS − `recent_short` | +0.04493506 | [0.03748531, 0.05266332] |
| abrupt | LaplaceCTS − `resolved_tfidf` | +0.05430832 | [0.04708810, 0.06196724] |

主效应、次效应及直接比较的估计和区间与发布表一致，最大浮点差为 `5.0e-16`，未发现超出 `1e-12` 容差的差异。请 M4 登记本次复核回执。

<details>
<summary>独立复算脚本与运行方式</summary>

将[正式 E1 原包](https://github.com/EzzyTheKiddo/ARIN_7101_Final_Project/releases/download/m4-m5-experiment-archives-20261204/m4_e1_formal_20261203_v1.zip) 保存为 `run.zip` 并解压。把[发布的 E1 表](https://github.com/Space-ash/ARIN_7101_Final_Project/tree/163be9add1c38d7d40bb1b2f026d4695c87a9f4c/deliverables/m4_experiment_results_20261203/e1)中的 `episode_metrics.csv`、`primary_effects.csv`、`secondary_effects.csv` 和 `direct_comparisons.csv` 以原始字节保存到同级 `published/` 目录。将下方脚本保存为 `independent.py`，安装 NumPy 和 pandas 后运行 `python independent.py`。

```python
import hashlib, json, gzip
from pathlib import Path
import numpy as np
import pandas as pd
r=Path('m4_e1_formal_20261203_v1')
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(Path('run.zip'))=='dc181664ac9016d0bba5086d4d8e849b5b2a6e1291b1f6528abc0b91738cf0d5'
assert sha(r/'manifest.json')=='f8334a0b11118cf6a693a0f5227413779ae0d5f9dd594b11887178b03fc6ac1d'
manifest=json.loads((r/'manifest.json').read_bytes())
assert len(manifest['files'])==27
assert all(sha(r/p)==h for p,h in manifest['files'].items())
p3=['scenario','seed','method']
p4=['scenario','seed','t','arm']
p5=['scenario','seed','method','alg_seed','t']
metrics=['y','cost','utility','coverage','outdated']
seeds={'stable':range(930000,930030),'abrupt':range(930100,930130)}
arms=['recent_short','recent_long','tfidf','resolved_tfidf']
methods=arms+['LaplaceCTS','RuleRouter','TS']
source={ (d['scenario'],d['seed']):len(d['probes']) for d in map(json.loads,gzip.open(r/'data/evaluation_dialogues.jsonl.gz','rt')) }
assert source=={(sc,s):300 for sc in seeds for s in seeds[sc]}
t=json.loads((r/'audit/truth_checks.json').read_bytes())
questions={(d['scenario'],d['seed'],q['t']) for d in t for q in d['questions'] if q['passed'] and not q['errors'] and (q['stored_gold'],q['stored_evidence'],q['stored_old_values'])==(q['derived_gold'],q['derived_evidence'],q['derived_old_values'])}
assert questions=={(sc,s,t) for sc,s in source for t in range(300)}
def read(n): return pd.read_csv(r/f'tables/{n}.csv',float_precision='round_trip')
def pub(n):
    p=Path(f'published/{n}.csv')
    assert sha(p)==manifest['files'][f'tables/{n}.csv']
    return pd.read_csv(p,float_precision='round_trip')
o=read('evaluation_outcomes'); a=read('replay')
assert set(o[p4].itertuples(index=False,name=None))=={(*k,arm) for k in questions for arm in arms} and len(o)==72000
assert set(a[p5].itertuples(index=False,name=None))=={(sc,s,m,g,t) for sc,s,t in questions for m in methods for g in (17,37)} and len(a)==252000
f=a.method.isin(arms); assert a.loc[f,'method'].equals(a.loc[f,'arm'])
linked=a.merge(o[p4+metrics],on=p4,validate='many_to_one',suffixes=('','_source'),how='left',indicator=True)
assert linked._merge.eq('both').all()
err_feedback=np.abs(linked[metrics].to_numpy()-linked[[m+'_source' for m in metrics]].to_numpy()).max(axis=0)
assert max(err_feedback)<=1e-12
assert np.max(np.abs(o.utility-o.y+o.cost/1024))<=1e-12
d=a.groupby(p3+['alg_seed'])[metrics].mean().groupby(p3).mean()
p=pub('episode_metrics').set_index(p3).sort_index()
assert p.index.equals(d.index) and len(d)==420
err_episode=np.abs(d-p).max()
assert max(err_episode)<=1e-12
print('matched selected-arm feedback:',dict(zip(metrics,err_feedback)))
print('max differences, all 420 published rows:',err_episode.to_dict())
rng=np.random.default_rng(2026)
checks=[]
for sc,ref in [('stable','recent_short'),('abrupt','resolved_tfidf')]:
    w=d.loc[sc].utility.unstack('method').sort_index()
    for m,n in [('LaplaceCTS','primary_effects'),('TS','secondary_effects')]:
        dif=(w[m]-w[ref]).to_numpy()
        draws=rng.choice(dif,(2000,len(dif))).mean(axis=1)
        probs=[.025,.975]+([.0125,.9875] if m=='LaplaceCTS' else [])
        cols=['effect','low','high']+(['family_low','family_high'] if m=='LaplaceCTS' else [])
        expected=pub(n).query('scenario==@sc').iloc[0][cols].to_numpy(dtype=float)
        value=np.r_[dif.mean(),np.quantile(draws,probs)]
        checks.extend(abs(expected-value))
        print(sc,m,ref,dict(zip(cols,value)))
rng=np.random.default_rng(2026)
for sc in ('stable','abrupt'):
    ix=rng.integers(0,30,(2000,30))
    for m in ('TS','RuleRouter'):
        for metric in metrics:
            w=d.loc[sc][metric].unstack('method').sort_index()
            dif=(w.LaplaceCTS-w[m]).to_numpy()
            target=pub('direct_comparisons').query('scenario==@sc and reference==@m and metric==@metric')
            assert len(target)==1
            expected=target.iloc[0][['effect','low','high']].to_numpy(dtype=float)
            checks.extend(abs(expected-np.r_[dif.mean(),np.quantile(dif[ix].mean(axis=1),[.025,.975])]))
print('max difference across primary, secondary and direct effect/interval cells:',max(checks))
assert max(checks)<=1e-12
```

</details>
## M5 图注核对

- **F1**：正式 E1 的固定参照分别是 stable 的 `recent_short` 和 abrupt 的 `resolved_tfidf`。千问的主参照为 RuleRouter。每项主比较显示 97.5% 区间，两个场景在各自实验内分别校正。
- **A1**：正式 E1 的阶段面板使用探索性 95% 区间。千问阶段面板只显示描述性均值。abrupt 后半段相对 RuleRouter 的正均值仅描述该阶段。

本次核对范围为已发布的[图表交接说明](M5_RESULTS_HANDOFF_20261204.md)及[图注修订回执](M5_REVIEW_FOLLOWUP_20261206.md)中的参照、区间与措辞。

"""Scientific figures and reproducible evidence export for verified M5 results."""
from __future__ import annotations
from datetime import datetime, timezone
import html
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
if __package__:
    from . import m5_results as data
else:
    import m5_results as data

ROOT = Path(__file__).resolve().parents[1]
COLORS = ('#2878A5', '#E8AA44', '#8C6BB1', '#46A293')
METHOD_COLORS = (*COLORS, '#727B88', '#C54C4C', '#172E42')
LABELS = {'recent_short': 'Short window', 'recent_long': 'Long window', 'tfidf': 'TF-IDF',
          'resolved_tfidf': 'Resolved TF-IDF', 'TS': 'TS', 'LaplaceCTS': 'CTS', 'RuleRouter': 'RuleRouter'}
FIGURES = {
    'F1_primary_effects': dict(position='正文', title='Primary utility contrasts',
        question='CTS 对各实验预设主参照的效用差是多少？',
        claim='正式 E1 对预选固定臂的效用差为正；千问对 RuleRouter 的效用差为负。',
        sources={'E1': ['e1/primary_effects.csv'], 'Qwen': ['full_effects.csv']},
        filter='E1: CTS versus preselected fixed arm; Qwen: primary=true (CTS versus RuleRouter, utility)',
        axes='x: paired utility difference; y: scenario and explicit reference',
        interval='97.5% percentile interval per contrast; two-scenario family separately within each study',
        caption='每组每场景 30 条独立对话，每条 300 题；算法种子在对话内平均。两组使用不同对话种子和主参照。现有 97.5% 区间按两个实验分别校正，各覆盖两个场景；不提供四项联合比较的 95% 家族覆盖保证。区间来自发布表，并已从对话表独立复算。'),
    'F2_accuracy_cost': dict(position='正文', title='Accuracy and input-length trade-offs',
        question='七种方法在准确率与输入成本之间如何取舍？',
        claim='两组实验的两个场景中，RuleRouter 的平均效用均最高；准确率和成本仍须分开观察。',
        sources={'E1': ['e1/episode_metrics.csv', 'e1/method_summary.csv'], 'Qwen': ['full_dialogues.csv', 'full_methods.csv']},
        filter='All seven methods, separate study/scenario panels; means recomputed from dialogue tables',
        axes='x: complete-input length proxy; y: accuracy (%)', interval='Descriptive means; no intervals',
        caption='每面板 30 条独立对话。每个点为对话等权均值，七方法均保留。输入长度是正则计数代理，并非模型 token 或人民币费用；本图不表示方法差异的显著性。'),
    'F3_decomposition': dict(position='正文', title='Decomposing the fixed-reference utility contrast',
        question='CTS 对固定臂的效用差由准确率和长度成本怎样构成？',
        claim='效用差同时包含准确率收益与长度成本变化，不能只用准确率解释。',
        sources={'E1': ['e1/episode_metrics.csv', 'e1/primary_effects.csv'], 'Qwen': ['full_dialogues.csv', 'full_effects.csv']},
        filter='CTS minus development-preselected fixed arm, within each study/scenario',
        axes='x: study/scenario; y: contribution in utility units',
        interval='95% percentile interval on total only; unadjusted E1 and exploratory Qwen fixed contrasts',
        caption='每个比较有 30 对对话。ΔU=Δ准确率−0.5×Δ输入长度/512；准确率分量用 0–1 单位。条形只表示均值分量，黑点及区间表示总效用差；不得通过相减区间端点构造分量区间。这里统一展示 95% 区间；E1 主检验的 97.5% 区间见 F1。'),
    'F4_E2_ablation': dict(position='正文', title='Query-feature ablation on the formal-source dialogues',
        question='保留查询特征相对于常量特征改变了哪些指标？',
        claim='完整特征提高 CTS 的平均效用，同时改变准确率、成本、覆盖率和旧值率。',
        sources={'E1': ['e2/episode_metrics.csv', 'e2/variant_dialogue_differences.csv', 'e2/variant_effects.csv']},
        filter='method=LaplaceCTS; variant=constant_features; direction=default_minus_variant',
        axes='x: full minus constant; y: scenario; separate axis for each metric',
        interval='Published exploratory 95% paired-dialogue intervals; means and paired values checked',
        caption='每场景 30 条对话，沿用正式 E1 对话；这项消融是探索性分析。准确率、覆盖率和旧值率以百分点表示，成本使用长度代理，效用保持原单位。各面板独立横轴，正值不都代表改善：成本和旧值率升高须单独解释。'),
    'A1_phase_effects': dict(position='附录', title='Utility contrasts before and after the midpoint',
        question='整体差异是否掩盖了前后半段的变化？',
        claim='阶段差异随场景和参照变化；千问 abrupt 后半段对 RuleRouter 的正均值不代表全程优势。',
        sources={'E1': ['e3/phase_effects.csv', 'e3/phase_summary.csv'], 'Qwen': ['full_phases.csv']},
        filter='CTS minus fixed/RuleRouter; utility; pre=t0..149, post=t150..299',
        axes='x: mean utility difference; y: phase',
        interval='E1: published exploratory 95%; Qwen: descriptive means, no supplied intervals',
        caption='每阶段仍为同一组 30 条对话，每条 150 题。固定参照 fixed: stable=recent_short; abrupt=resolved_tfidf。E1 有探索性 95% 区间；千问仅有阶段均值，因此只画点。阶段间同时发生历史长度、学习状态和题型构成变化，不能将前后差异归因于单一机制。'),
    'A2_E2_query_selection': dict(position='附录', title='CTS arm choices by question type and feature setting',
        question='完整与常量特征下，CTS 对不同题型选择哪些上下文？',
        claim='按题型拆分的选臂比例补充解释特征消融，但不能独立证明收益机制。',
        sources={'E1': ['e2/default_arm_choice_by_query_summary.csv', 'e2/constant_features_arm_choice_by_query_summary.csv']},
        filter='method=LaplaceCTS; both scenarios, both question types, four arms, two variants',
        axes='x: conditional arm share (%); y: feature setting', interval='Descriptive dialogue-weighted shares; no intervals',
        caption='每个场景和题型均有 30 条有效对话。先平均对话内算法种子，再对有效对话等权统计；不是将所有题目直接混合计数。题数和有效对话数保留在 CSV。本制图入口读取发布比例；原始轨迹的独立核对由单独的归档复核脚本完成，并记录在复核回执中。'),
    'A3_Qwen_routing': dict(position='附录', title='Qwen replay: routing by scenario and phase',
        question='真实 API 回答器下，三种选择器在各阶段如何分配上下文？',
        claim='TS、CTS 和 RuleRouter 的选臂分布不同，比例变化须结合效用结果解释。',
        sources={'Qwen': ['full_routing.csv']},
        filter='TS, LaplaceCTS, RuleRouter; four arms; pre/post; omitted zero-count arms restored after group validation',
        axes='x: arm share (%); y: method', interval='Descriptive replay counts; no intervals',
        caption='每场景 30 条独立对话。每个方法/阶段分母为 30×150×2=9,000 次回放选择，两个算法种子不是独立对话。各对话题数相等；空缺的零计数臂补零前先检查完整分组和分母。'),
    'A4_Qwen_answer_status': dict(position='附录', title='Qwen four-arm answer outcomes',
        question='四个上下文臂各自产生哪些评分结果？',
        claim='API 传输成功不代表答案正确，未知与旧值回答仍占一部分。',
        sources={'Qwen': ['full_answer_status.csv', 'full_methods.csv', 'full_summary.json']},
        filter='All four arms; correct/outdated/unknown/other; both scenarios',
        axes='x: response proportion (%); y: context arm', interval='Descriptive response counts; no intervals',
        caption='每个场景有 30 条对话，每场景每臂分母为 30×300=9,000 个回答；两个场景、四个臂共 72,000 个响应。分类为正确、旧值、UNKNOWN 和其他错误；这是回答评分分类，不是 HTTP/API 状态。算法回放复用这些响应，不增加调用次数；3 次额外重试不计入回答分类分母。'),
    'A5_Qwen_API_cost': dict(position='附录', title='Estimated API usage costs',
        question='依据记录的 token 用量和实验单价，试点及整批实验的 API 费用估算是多少？',
        claim='API token/人民币成本与优化目标中的输入长度代理是不同量。',
        sources={'Qwen': ['pilot_question_cost.csv', 'full_execution_summary.json']},
        filter='All 50 pilot questions, each four arms; usage-based full-plus-pilot estimates and reserve',
        axes='left: pilot scenario and estimated CNY per four-arm question; right: estimated API cost (CNY)',
        interval='Descriptive observations and accounting upper bound, not a confidence interval',
        caption='左图为试点 50 道问题、200 次调用，每场景 2 条对话、25 道问题，每点合计四臂估算费用。同一对话中的问题相关，不作为 50 个独立对话。右图为完整千问批次加试点的已知用量估算费用，以及含未知用量预留的核算上界。按记录的 token 用量和实验单价估算，最终费用以账户账单为准；预留上界不是统计置信区间。'),
    'A6_E1_cumulative': dict(position='附录', title='E1 cumulative paired utility differences',
        question='CTS 对各参照的累计效用差如何随题序变化？',
        claim='累计曲线展示过程差异；对固定臂的累计差不是理论 regret。',
        sources={'E1': ['e3/cumulative_effects.csv', 'e1/episode_metrics.csv']},
        filter='All 300 question positions; CTS minus fixed, TS and RuleRouter; both scenarios',
        axes='x: completed questions (1..300); y: cumulative paired utility difference',
        interval='Published exploratory pointwise 95% bands; not simultaneous bands',
        caption='每场景 30 条对话，先平均算法种子。固定参照 fixed: stable=recent_short; abrupt=resolved_tfidf。两面板独立纵轴，虚线标出第 150 题。阴影为逐点 95% 区间，不能按整条曲线的同时覆盖概率解读；末点已与 300 倍对话级平均效用差核对。千问未提供对应过程表，本图仅展示 E1。'),
}


def finish(fig, title, note, *, pilot=False, responses=False):
    fig.suptitle(title, fontsize=16, x=.04, ha='left', y=.985)
    subtitle = ('Pilot: 50 questions / 200 requests; descriptive accounting' if pilot else
                '30 independent dialogues per scenario / algorithm seeds averaged within dialogue')
    if responses:
        subtitle = '30 independent dialogues per scenario / four-arm response scores'
    fig.text(.04, .925, subtitle + '  |  HUMAN REVIEW PENDING', fontsize=9, color='#526175')
    fig.tight_layout(rect=(.02, .15, .99, .9))
    fig.text(.04, .035, note, fontsize=9, color='#526175', va='bottom')


def build_figures(results):
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'axes.spines.top': False,
                         'axes.spines.right': False, 'font.size': 10, 'svg.fonttype': 'none'})
    tables = {k: f.copy() for k, f in results['tables'].items()}
    figures = {}
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.3), sharex=True)
    for ax, study in zip(axes, ('E1', 'Qwen')):
        f = tables['F1_primary_effects'].query('study == @study').set_index('scenario').loc[list(data.SCENES)]
        for i, row in enumerate(f.itertuples()):
            ax.plot([row.ci_low, row.ci_high], [i, i], lw=3, color=COLORS[0])
            ax.plot(row.effect, i, 'o', color=COLORS[0])
            ax.annotate(f'{row.effect:+.4f}', (row.effect, i), xytext=(0, 12), textcoords='offset points', ha='center', fontsize=9)
        ax.set_yticks([0, 1], [f'{s}\nCTS - {LABELS[r]}' for s, r in zip(f.index, f.reference)])
        ax.set_ylim(1.6, -.6); ax.axvline(0, color='#64748B', ls=':')
        ax.set_xlabel('Paired mean utility difference'); ax.set_title(study)
    finish(fig, FIGURES['F1_primary_effects']['title'], '97.5% percentile intervals: two primary scenarios adjusted separately within each study.\nThese intervals do not provide 95% family coverage across all four contrasts. Different seeds and references.')
    figures['F1_primary_effects'] = fig
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.5), sharex=True, sharey=True)
    for ax, (study, s) in zip(axes.flat, data.itertools.product(('E1', 'Qwen'), data.SCENES)):
        f = tables['F2_accuracy_cost'].query('study == @study and scenario == @s').set_index('method')
        for i, (m, color) in enumerate(zip(data.METHODS, METHOD_COLORS), 1):
            row = f.loc[m]; ax.scatter(row.cost, row.accuracy_percent, color=color, s=60, label=f'{i}. {LABELS[m]}')
            offset = {1: (-12, -3), 5: (6, -11), 6: (19, -10), 7: (19, 9)}.get(i, (6, 6))
            arrow = dict(arrowstyle='-', color=color, lw=.6) if i in (6, 7) else None
            ax.annotate(str(i), (row.cost, row.accuracy_percent), xytext=offset,
                        textcoords='offset points', fontsize=8, arrowprops=arrow)
        ax.set_title(f'{study} / {s}'); ax.set_xlabel('Complete-input length proxy'); ax.set_ylabel('Accuracy (%)'); ax.grid(alpha=.12)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', bbox_to_anchor=(.5, .09), ncol=4, frameon=False, fontsize=9)
    finish(fig, FIGURES['F2_accuracy_cost']['title'], 'Dialogue-weighted means. Input length is not API tokens or CNY. All seven methods retained; no intervals.')
    figures['F2_accuracy_cost'] = fig
    fig, ax = plt.subplots(figsize=(11, 5.7))
    f = tables['F3_decomposition']; x = np.arange(len(f))
    ax.bar(x-.18, f.accuracy_component, .36, label='Accuracy contribution (0-1)', color=COLORS[0])
    ax.bar(x+.18, f.cost_component, .36, label='Cost contribution', color=COLORS[1])
    ax.vlines(x, f.low, f.high, color='#172E42', lw=2)
    ax.scatter(x, f.effect, color='#172E42', label='Total utility; 95% interval', zorder=4)
    ax.set_xticks(x, [f'{r.study} / {r.scenario}\nvs {LABELS[r.reference]}' for r in f.itertuples()])
    ax.set_ylabel('Contribution in utility units'); ax.axhline(0, color='#64748B', lw=.8); ax.legend(fontsize=9)
    finish(fig, FIGURES['F3_decomposition']['title'], 'Delta utility = delta accuracy - 0.5 x delta input length / 512. Component bars are means only.\nAll total intervals here are 95%: E1 unadjusted; Qwen fixed-reference exploratory. E1 adjusted intervals appear in F1.')
    figures['F3_decomposition'] = fig
    fig, axes = plt.subplots(2, 3, figsize=(12, 7))
    units = {'y': 'Accuracy (percentage points)', 'cost': 'Input length (proxy)', 'utility': 'Utility',
             'coverage': 'Coverage (percentage points)', 'outdated': 'Old-value rate (percentage points)'}
    for ax, metric in zip(axes.flat, data.METRICS):
        f = tables['F4_E2_ablation'].query('metric == @metric').set_index('scenario').loc[list(data.SCENES)]
        ax.hlines([0, 1], f.display_low, f.display_high, lw=3, color=COLORS[0]); ax.scatter(f.display_effect, [0, 1], color=COLORS[0])
        ax.axvline(0, color='#64748B', ls=':'); ax.set_yticks([0, 1], data.SCENES); ax.set_ylim(1.5, -.5)
        ax.set_title(units[metric], fontsize=11); ax.set_xlabel('Full minus constant')
    axes.flat[-1].axis('off')
    finish(fig, FIGURES['F4_E2_ablation']['title'], 'Exploratory 95% paired-dialogue intervals reused from M4; independent axis scales.\nPositive cost/old-value differences are not improvements. Reusing E1 dialogues does not add independent samples.')
    figures['F4_E2_ablation'] = fig
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    for ax, (study, s) in zip(axes.flat, data.itertools.product(('E1', 'Qwen'), data.SCENES)):
        for j, (comp, label) in enumerate([('cts_vs_fixed', 'CTS - fixed'), ('cts_vs_router', 'CTS - RuleRouter')]):
            f = tables['A1_phase_effects'].query('study == @study and scenario == @s and comparison == @comp').set_index('phase').loc[list(data.PHASES)]
            y = np.array([0, 1]) + (j-.5)*.17
            if study == 'E1': ax.hlines(y, f.low, f.high, color=COLORS[j], lw=2)
            ax.scatter(f.effect, y, color=COLORS[j], label=label)
        ax.set_yticks([0, 1], ['Pre: 1-150', 'Post: 151-300']); ax.set_ylim(1.5, -.5); ax.axvline(0, color='#64748B', ls=':')
        ax.set_title(f'{study} / {s}' + (' (means only)' if study == 'Qwen' else ' (95% intervals)'))
        ax.set_xlabel('CTS minus reference: utility')
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', bbox_to_anchor=(.5, .09), ncol=2, frameon=False)
    finish(fig, FIGURES['A1_phase_effects']['title'], 'Fixed: stable=recent_short; abrupt=resolved_tfidf. E1 intervals are exploratory; Qwen shows means only.\nThe same dialogues appear in both phases. Phase differences do not identify a single causal switching effect.')
    figures['A1_phase_effects'] = fig
    for name, is_query in [('A2_E2_query_selection', True), ('A3_Qwen_routing', False)]:
        fig, axes = plt.subplots(2, 2, figsize=(12, 7.5))
        levels = data.QTYPES if is_query else data.PHASES
        for ax, (s, level) in zip(axes.flat, data.itertools.product(data.SCENES, levels)):
            dimension, key = ('qtype', 'variant') if is_query else ('phase', 'method')
            f = tables[name]; f = f[f.scenario.eq(s) & f[dimension].eq(level)].set_index([key, 'arm'])
            groups = ['default', 'constant_features'] if is_query else ['TS', 'LaplaceCTS', 'RuleRouter']
            labels = ['Full features', 'Constant features'] if is_query else ['TS', 'CTS', 'RuleRouter']
            left = np.zeros(len(groups))
            for arm, color in zip(data.ARMS, COLORS):
                width = np.array([f.loc[(g, arm), 'share'] * 100 for g in groups])
                ax.barh(range(len(groups)), width, left=left, label=LABELS[arm], color=color, height=.55); left += width
            ax.set_yticks(range(len(groups)), labels); ax.invert_yaxis(); ax.set_xlim(0, 100); ax.set_xlabel('Arm share (%)')
            ax.set_title(f'{s} / {level}')
        handles, labels = axes[0, 0].get_legend_handles_labels()
        fig.legend(handles, labels, loc='lower center', bbox_to_anchor=(.5, .09), ncol=4, frameon=False)
        note = ('Conditional shares averaged equally over valid dialogues; all strata have n=30. No intervals.' if is_query else
                '9,000 replay selections per method/phase = 30 dialogues x 150 questions x 2 algorithm seeds. No intervals.')
        finish(fig, FIGURES[name]['title'], note)
        figures[name] = fig
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.8))
    statuses = ['correct', 'outdated', 'unknown', 'other']; scolors = ['#46A293', '#C54C4C', '#8A94A2', '#E8AA44']
    for ax, s in zip(axes, data.SCENES):
        f = tables['A4_Qwen_answer_status'].query('scenario == @s').set_index(['arm', 'status']); left = np.zeros(4)
        for status, color in zip(statuses, scolors):
            widths = np.array([f.loc[(a, status), 'share'] * 100 for a in data.ARMS])
            ax.barh(range(4), widths, left=left, color=color, label=status); left += widths
        ax.set_yticks(range(4), [LABELS[a] for a in data.ARMS]); ax.invert_yaxis(); ax.set_xlim(0, 100); ax.set_xlabel('Response proportion (%)'); ax.set_title(s)
    handles, labels = axes[0].get_legend_handles_labels(); fig.legend(handles, labels, loc='lower center', bbox_to_anchor=(.5, .09), ncol=4, frameon=False)
    finish(fig, FIGURES['A4_Qwen_answer_status']['title'], '9,000 responses per arm/scenario; 72,000 responses overall. These are answer scores, not transport statuses.\nSuccessful API requests can still return UNKNOWN, outdated or other incorrect answers.', responses=True)
    figures['A4_Qwen_answer_status'] = fig
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.8))
    pilot = tables['A5_Qwen_API_cost']; execution = results['qwen_execution']
    for i, s in enumerate(data.SCENES):
        f = pilot[pilot.scenario.eq(s)].sort_values(['seed', 't'])
        jitter = np.linspace(-.14, .14, len(f))
        axes[0].scatter(i+jitter, f.charged_cny, color=COLORS[i], alpha=.8, s=22)
    axes[0].set_xticks([0, 1], [f'{s}\n{len(pilot[pilot.scenario.eq(s)])} questions / {pilot[pilot.scenario.eq(s)].seed.nunique()} dialogues' for s in data.SCENES])
    axes[0].set_ylabel('Estimated CNY per pilot question (four arms)'); axes[0].set_title('Pilot usage estimates'); axes[0].ticklabel_format(axis='y', style='sci', scilimits=(0, 0))
    known = float(execution['confirmed_usage_cny']) + pilot.charged_cny.sum()
    upper = float(execution['spend_upper_cny'])
    bars = axes[1].bar(['Known usage', 'Including reserve'], [known, upper], color=[COLORS[0], COLORS[1]], width=.55)
    axes[1].bar_label(bars, labels=[f'{known:.7f}', f'{upper:.7f}'], padding=5, fontsize=9)
    axes[1].set_ylim(0, upper*1.2); axes[1].set_ylabel('Estimated API cost (CNY)'); axes[1].set_title('Full run + pilot')
    finish(fig, FIGURES['A5_Qwen_API_cost']['title'], 'Estimated from recorded token usage and experiment unit prices; final charges follow the account bill.\nThe reserve is an accounting upper bound, not a confidence interval. Full: 72,003 attempts; pilot: 200 requests.', pilot=True)
    figures['A5_Qwen_API_cost'] = fig
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.8))
    for ax, s in zip(axes, data.SCENES):
        for comp, color, label in zip(['cts_vs_fixed', 'cts_vs_ts', 'cts_vs_router'], [COLORS[0], COLORS[1], '#C54C4C'], ['CTS - fixed', 'CTS - TS', 'CTS - RuleRouter']):
            f = tables['A6_E1_cumulative'].query('scenario == @s and comparison == @comp').sort_values('t')
            ax.plot(f.t+1, f.effect, color=color, label=label); ax.fill_between(f.t+1, f.low, f.high, color=color, alpha=.15)
        ax.axhline(0, color='#64748B', lw=.8); ax.axvline(150, color='#64748B', ls=':'); ax.set_title(s)
        ax.set_xlabel('Completed questions'); ax.set_ylabel('Cumulative paired utility difference')
    axes[0].legend(fontsize=9)
    finish(fig, FIGURES['A6_E1_cumulative']['title'], 'Fixed: stable=recent_short; abrupt=resolved_tfidf. Exploratory pointwise 95% bands, not simultaneous bands.\nSeparate panel scales. Fixed-reference cumulative differences are not theoretical regret; E1 only.')
    figures['A6_E1_cumulative'] = fig
    return figures, tables


def report_text(results):
    t = results['tables']
    lines = ['# M5：正式 E1 与千问补充实验的图表解释', '',
             '负责人：Fang Ruiyu。状态：精简表技术核验完成，研究解释和成员验收待复核。', '',
             '本次分别使用正式 E1 与千问补充实验，每组 60 条合成对话、每场景 30 条、每条 300 题。算法种子 17 和 37 在对话内平均；独立单位始终为对话。两组对话种子不同，不能配对比较两种回答器，也不能将组间变化单独归因于 API 模型。', '',
             '## 主要结果', '', '| 实验 | 场景 | CTS 的参照 | 效用差 | 97.5% 区间 |', '|---|---|---|---:|---|']
    for r in t['F1_primary_effects'].itertuples():
        lines.append(f'| {r.study} | {r.scenario} | {r.reference} | {r.effect:+.6f} | [{r.ci_low:+.6f}, {r.ci_high:+.6f}] |')
    lines += ['', '正式 E1 中，CTS 相对开发阶段预选固定臂的效用差在两个场景均为正；千问实验以 RuleRouter 为主参照，两项差值及其校正区间均低于零。两个结论使用不同参照，彼此不矛盾。主比较的两个场景分别构成各实验内部的比较族。', '',
              '七方法结果中，RuleRouter 在两组实验的两个场景均取得最高平均效用。该排名是描述性结果，不能据此宣称其对所有方法都达到统计显著优势。准确率与输入长度的完整取舍见 F2。', '',
              '| 实验/场景 | 准确率分量 | 成本分量 | 总效用差 |', '|---|---:|---:|---:|']
    for r in t['F3_decomposition'].itertuples():
        lines.append(f'| {r.study}/{r.scenario} | {r.accuracy_component:+.6f} | {r.cost_component:+.6f} | {r.effect:+.6f} |')
    lines += ['', '上表和 F3 均以各场景预选固定臂为参照。成本分量为 −0.5×输入长度差/512，准确率分量使用 0–1 单位；两者相加得到总效用差。分量均值不提供各自的置信区间，不能拆分总效用区间的端点。', '',
              '## E2 与过程分析', '']
    for r in t['F4_E2_ablation'].query("metric == 'utility'").itertuples():
        lines.append(f'- {r.scenario}：完整特征减常量特征的 CTS 效用差为 {r.effect:+.6f}，发布的探索性 95% 区间为 [{r.low:+.6f}, {r.high:+.6f}]。')
    qpost = t['A1_phase_effects'].query("study == 'Qwen' and scenario == 'abrupt' and phase == 'post' and comparison == 'cts_vs_router'").iloc[0]
    lines += ['', 'E2 沿用正式 E1 对话，不能视为新增独立验证。F4 同时保留五项指标，避免只报道效用收益。A2 展示按题型的选臂分布；比例变化与效用变化相容，但不足以独立识别具体收益机制。', '',
              f'千问 abrupt 后半段 CTS 对 RuleRouter 的平均效用差为 {qpost.effect:+.6f}。目前仅有阶段均值，没有对应区间，因此 A1 只画点，不把这项结果写成显著优势；全程主比较仍为负。E1 的累计和分层区间是探索性逐点或组内区间，不能当作同时置信带。', '',
              '## API 响应和成本', '']
    ex = results['qwen_execution']; known = float(ex['confirmed_usage_cny']) + t['A5_Qwen_API_cost'].charged_cny.sum()
    lines += [f'完整千问批次收齐 72,000 个四臂响应，用于 252,000 行算法回放；共有 72,003 次调用尝试。试点另有 200 次调用。按已知用量估算的费用合计 {known:.7f} 元，含未知用量预留的核算上界为 {float(ex["spend_upper_cny"]):.7f} 元。按记录的 token 用量和实验单价估算，最终费用以账户账单为准。预留上界不是统计置信区间。', '',
              '回答表按正确、旧值、UNKNOWN 和其他错误分类；传输成功不等于答对。A4 每场景每臂的分母为 9,000，两场景四臂共 72,000；3 次额外重试不计入分母。A5 每个试点问题表示四臂合计估算费用；没有将 50 道问题当作 50 个独立对话。记录的 token、延迟和估算费用保存在千问支持表中，与用于效用的输入长度代理分开。', '',
              '## 核验范围与后续需求', '',
              f'已核对两份索引及其绑定的 {results["verification"]["bound_files"]} 个文件，检查完整对话/方法网格、效用公式、对话均值、配对差和数据来源绑定。从发布的对话级数据独立复算 E1 主比较、TS 对固定臂及两个直接比较的区间，也复算千问全部发布区间。千问导出只有十位有效数字，比较使用有界舍入容差。', '',
              '本制图入口读取精简结果，核对配对均值、分母和累计末点；E2/E3 区间沿用发布值。原始 ZIP 的接收、E1 公开历史真值和所选臂对账、E2 选臂比例及 E3 过程均值重建由 m5_archive_review.py 单独执行，结果见随交接包提供的归档复核回执。仅运行制图命令不代表完成原包复核。正式 E1 的运行登记和人工签收状态由负责成员维护。', '',
              '对本次四组正文图和六组附录图，结论为“现有结果足够”，不申请新的 API 调用或实验。若要主张千问后半段显著优于 RuleRouter，则需先从现有归档导出对话级阶段指标及配对区间；若要比较回答器造成的效果，则需另行设计匹配对话实验，本批结果不作这种主张。E4–E7 保留原 n=3 开发来源，仅作历史探索材料。', '',
              '## AI 辅助与编辑记录', '',
              '代码、测试与文字初稿由 Codex 按用户要求协助生成；按 academic-humanizer 的要求核对证据和措辞。此次编辑明确了两组主参照、区间范围、负向结果、费用单位和研究边界，没有改变源表数值、引用或伪造人工签收。Fang Ruiyu 与 M3/M4 仍需理解并复核图型、统计口径和解释。slides 与视频未制作。', '']
    return '\n'.join(lines)


def export_visual_evidence(figures, tables, source_path, render_id, output_root=None):
    data.require(bool(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}', render_id)), 'Invalid render ID')
    results = data.load_results(source_path)  # Re-read bindings immediately before export.
    data.require(set(figures) == set(tables) == set(results['tables']) == set(FIGURES), 'Figure/table IDs differ')
    for name, expected in results['tables'].items():
        pd.testing.assert_frame_equal(tables[name], expected, check_exact=True)
    target = (Path(output_root) if output_root else ROOT/'outputs'/'m5_results') / render_id
    target = target.resolve()
    for bundle in results['bundles'].values():
        data.require(not target.is_relative_to(bundle['root']), 'Output inside source')
    target.mkdir(parents=True, exist_ok=False)
    for area in ('figures', 'tables', 'reports', 'config/code', 'sources/E1', 'sources/Qwen'):
        (target / area).mkdir(parents=True, exist_ok=True)
    for name, fig in figures.items():
        for ext in ('png', 'svg'):
            fig.savefig(target/'figures'/f'{name}.{ext}', dpi=170, facecolor='white')
        tables[name].to_csv(target/'tables'/f'figure_{name}.csv', index=False, lineterminator='\n')
    for name, frame in results['supporting'].items():
        frame.to_csv(target/'tables'/f'{name}_support.csv', index=False, lineterminator='\n')
    captions = ['# 图注与取数记录', '']
    detailed = {}
    for name, meta in FIGURES.items():
        captions += [f'## {name} · {meta["title"]}', '', meta['caption'], '',
                     f'过滤/变换：{meta["filter"]}。坐标及单位：{meta["axes"]}。区间：{meta["interval"]}。', '']
        bindings = {study: {filename: results['bundles'][study]['inventory'][filename] for filename in names}
                    for study, names in meta['sources'].items()}
        detailed[name] = dict(meta, source_sha256=bindings, csv=f'tables/figure_{name}.csv',
                              independent_unit='dialogue',
                              n_dialogues_per_scenario=2 if name=='A5_Qwen_API_cost' else 30)
    (target/'reports/captions.md').write_text('\n'.join(captions), encoding='utf-8')
    narrative = report_text(results)
    (target/'reports/figure_interpretations.md').write_text(narrative, encoding='utf-8')
    (target/'reports/verification.json').write_text(json.dumps(results['verification'], indent=2), encoding='utf-8')
    portable = dict(results['spec'])
    for study, bundle in results['bundles'].items():
        for name in bundle['inventory']:
            dest = target/'sources'/study/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(bundle['root']/name, dest)
        key = 'e1' if study == 'E1' else 'qwen'
        portable[key] = dict(portable[key], path=f'../sources/{study}')
    (target/'config/source_selection.json').write_text(json.dumps(portable, indent=2), encoding='utf-8')
    # Capture every script imported by the unified adapter, plus the regression test.
    names = ['m5_results.py', 'm5_results_figures.py', 'm5_pipeline.py', 'm5_visuals.py', 'm5_sensitivity.py',
             'm5_extensions.py', 'm5_raw.py', 'm5_query_selection.py', 'm4_analysis.py', 'm4_temporal.py', 'm4_protocol.py', 'test_m5_results.py']
    for name in names:
        shutil.copyfile(Path(__file__).parent/name, target/'config/code'/name)
    cards = ''.join(f'<section><h2>{name} · {html.escape(meta["title"])}</h2><p>{html.escape(meta["claim"])}</p>'
                    f'<img src="figures/{name}.png" alt="{name}"><p>{html.escape(meta["caption"])}</p>'
                    f'<a href="figures/{name}.svg">SVG</a> · <a href="tables/figure_{name}.csv">CSV</a></section>'
                    for name, meta in FIGURES.items())
    page = f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>M5 E1 与千问图表</title>
<style>body{{font:16px/1.7 system-ui;max-width:1200px;margin:30px auto;padding:0 24px;background:#f3f6fa;color:#20344a}}section{{background:white;padding:24px;margin:24px 0}}img{{width:100%}}a{{color:#2166ac}}pre{{white-space:pre-wrap;font:15px/1.7 system-ui}}</style>
<h1>M5：正式 E1 与千问补充实验</h1><p>4 组正文图 + 6 组附录图。技术核验完成，人工复核待完成。两组各 60 条合成对话，种子不同。</p>
<p><a href="reports/figure_interpretations.md">Markdown 解释报告</a> · <a href="reports/captions.md">图注与取数记录</a> · <a href="reports/figure_manifest.json">来源与输出哈希</a></p>
<details><summary>在本页阅读结果解释</summary><pre>{html.escape(narrative)}</pre></details>{cards}</html>'''
    (target/'index.html').write_text(page, encoding='utf-8')
    git = shutil.which('git')
    base_commit = None
    if git:
        completed = subprocess.run([git, '-C', str(ROOT), 'rev-parse', 'HEAD'], capture_output=True, text=True)
        if completed.returncode == 0:
            base_commit = completed.stdout.strip()
    manifest = dict(schema='m5-compact-figures-v1', render_id=render_id,
                    created_utc=datetime.now(timezone.utc).isoformat(), status='technical_checks_passed_human_review_pending',
                    source_selection_sha256=data.digest(source_path),
                    source_indexes={study: bundle['inventory']['result_index.json'] for study, bundle in results['bundles'].items()},
                    source_runs={'E1': results['manifest']['run_id'], 'Qwen': results['bundles']['Qwen']['index']['full_run']},
                    workspace_base_commit=base_commit,
                    code_version_note='Actual plotting code is copied and hashed, including uncommitted edits; base commit is not the experiment execution commit.',
                    E1_original_archive_manifest_sha256=results['bundles']['E1']['index']['runs']['e1']['original_manifest_sha256'],
                    E1_original_archive_manifest_note='Original archive hash from index; normalized manifest has a different hash.',
                    verification=results['verification'], figures=detailed,
                    environment=dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__, matplotlib=matplotlib.__version__),
                    files={p.relative_to(target).as_posix(): data.digest(p) for p in sorted(target.rglob('*')) if p.is_file()})
    (target/'reports/figure_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    return target

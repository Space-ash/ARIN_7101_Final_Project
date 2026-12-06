"""Render grouped-accuracy figures from verified analysis tables, without rerunning policies."""

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


METHODS = ('LaplaceCTS', 'RuleRouter')
COLORS = ('#245f91', '#ad571f')
WINDOWS = ('short', 'long_only', 'beyond_long')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verified_groups(root):
    record = json.loads((root / 'audit/verification.json').read_bytes())
    name = 'tables/groups.csv'
    if digest(root / name) != record['files'][name]:
        raise ValueError('Grouped figure source hash mismatch')
    return pd.read_csv(root / name), {'verification_sha256': digest(root / 'audit/verification.json'),
                                     'groups_sha256': digest(root / name)}


def panel(ax, table, groups, labels, title):
    x = np.arange(len(groups))
    for i, (method, color) in enumerate(zip(METHODS, COLORS)):
        rows = table[table.method.eq(method)].set_index('group').loc[groups]
        values = 100 * rows.accuracy.to_numpy()
        bounds = 100 * rows[['accuracy_low_95', 'accuracy_high_95']].to_numpy()
        xx = x + (i - .5) * .34
        ax.bar(xx, values, width=.31, color=color, label=method, zorder=3)
        ax.errorbar(xx, values, yerr=np.maximum(0, np.vstack([values-bounds[:, 0], bounds[:, 1]-values])),
                    fmt='none', color='#283747', capsize=3, elinewidth=1, zorder=4)
        for position, value, bound in zip(xx, values, bounds[:, 1]):
            ax.text(position, max(value, bound) + 2, f'{value:.1f}', ha='center', fontsize=9, color=color)
    ax.set_title(title, loc='left', fontweight='bold', fontsize=12, pad=13)
    ax.set_xticks(x, labels, fontsize=9)
    ax.set_ylim(0, 112)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_ylabel('Group accuracy (%)')
    ax.grid(axis='y', color='#e3e8ed', linewidth=.7, zorder=0)
    ax.spines[['top', 'right', 'left']].set_visible(False)
    ax.spines['bottom'].set_color('#a3b0bb')
    ax.tick_params(axis='both', length=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--e1-analysis', type=Path, required=True)
    parser.add_argument('--balanced-analysis', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() and any(args.output.iterdir()):
        raise FileExistsError('Choose a new output directory')
    e1, e1_source = verified_groups(args.e1_analysis)
    balanced, balanced_source = verified_groups(args.balanced_analysis)
    args.output.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(11, 5.7))
    fig.subplots_adjust(left=.08, right=.98, bottom=.27, top=.78)
    groups = [f'{window}|{cue}' for window in WINDOWS for cue in ('pronoun', 'explicit')]
    labels = ['Short\nPronoun', 'Short\nExplicit ID', 'Long only\nPronoun', 'Long only\nExplicit ID',
              'Beyond long\nPronoun', 'Beyond long\nExplicit ID']
    selected = balanced[balanced.partition.eq('window_cue6')]
    panel(ax, selected, groups, labels, 'Balanced E1 extension: six equally represented groups')
    fig.text(.08, .91, 'Coverage across window and question types', fontsize=18, fontweight='bold', color='#173043')
    fig.text(.08, .84, '30 independent dialogues · 9,000 questions · 1,500 questions per group · frozen offline reader',
             fontsize=10, color='#475569')
    ax.legend(loc='upper center', bbox_to_anchor=(.5, -.22), ncols=2, frameon=False)
    fig.text(.08, .04, 'Exploratory 95% dialogue-bootstrap intervals. Observed zero does not establish a population probability of zero.',
             fontsize=8.7, color='#475569')
    for extension in ('png', 'svg'):
        fig.savefig(args.output / f'balanced_groups.{extension}', dpi=180, facecolor='white')
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.3))
    fig.subplots_adjust(left=.08, right=.98, bottom=.25, top=.75, wspace=.28)
    for ax, scenario in zip(axes, ('stable', 'abrupt')):
        panel(ax, e1[e1.scenario.eq(scenario) & e1.partition.eq('window3')], list(WINDOWS),
              ['Short', 'Long only', 'Beyond long'], scenario.title())
    fig.text(.08, .91, 'Original E1: post-hoc structural groups', fontsize=18, fontweight='bold', color='#173043')
    fig.text(.08, .82, '30 dialogues per scenario · unequal group sizes · pronoun cues perfectly confounded with short-window coverage',
             fontsize=9.6, color='#475569')
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', bbox_to_anchor=(.53, .07), ncols=2, frameon=False)
    fig.text(.08, .03, 'Exploratory 95% dialogue-bootstrap intervals. These three-group scores do not share the new six-group definition.',
             fontsize=8.7, color='#475569')
    for extension in ('png', 'svg'):
        fig.savefig(args.output / f'original_e1_groups.{extension}', dpi=180, facecolor='white')
    plt.close(fig)
    files = {p.name: digest(p) for p in args.output.iterdir() if p.is_file()}
    record = {'sources': {'original_E1': e1_source, 'balanced': balanced_source}, 'files': files,
              'code_sha256': digest(__file__), 'scope': 'New extension figures; independent of the older M5 package review.'}
    (args.output / 'figure_manifest.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    print('Wrote two PNG/SVG figures and source-bound manifest.')


if __name__ == '__main__':
    main()

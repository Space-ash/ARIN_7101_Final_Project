"""Independent offline numeric review of the original M5 E1/Qwen package.

No model calls, policy reruns, or writes to the received package. This script
reconstructs the saved E1/E2/E3 statistics separately from M5's checker.
"""
import argparse
import hashlib
import json
from itertools import product
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
PACKAGE = ARCHIVE = E1 = E2 = None
METRICS = ['y', 'cost', 'utility', 'coverage', 'outdated']
ARMS = ['recent_short', 'recent_long', 'tfidf', 'resolved_tfidf']
SCENES = ['stable', 'abrupt']
BASELINES = {'stable': 'recent_short', 'abrupt': 'resolved_tfidf'}
CHECKS = []


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(name):
    return pd.read_csv(PACKAGE / name)


def compare(actual, expected, atol=1e-11):
    np.testing.assert_allclose(actual, expected, rtol=2e-9, atol=atol)
    return float(np.max(np.abs(np.asarray(actual) - np.asarray(expected))))


def record(name, details):
    CHECKS.append({'check': name, 'status': 'PASS', **details})
    print(name, 'PASS', flush=True)


def diff(frame, scenario, method, reference, metric):
    wide = frame[frame.scenario.eq(scenario)].pivot(index='seed', columns='method', values=metric).sort_index()
    return (wide[method] - wide[reference]).to_numpy()


def main():
    global ROOT, PACKAGE, ARCHIVE, E1, E2
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True, help='Extracted immutable M5 review package.')
    parser.add_argument('--archive', type=Path, required=True, help='Original M5 review ZIP for SHA-256 verification.')
    parser.add_argument('--source-e1', type=Path, required=True, help='Original formal E1 run with manifest and saved replay.')
    parser.add_argument('--supplemental-run', type=Path, required=True, help='Original E2 run with default and constant-feature saved replay.')
    parser.add_argument('--output', type=Path, default=ROOT, help='Receipt destination, outside all source directories.')
    args = parser.parse_args()
    ROOT, PACKAGE, ARCHIVE = args.output.resolve(), args.package.resolve(), args.archive.resolve()
    E1, E2 = args.source_e1.resolve(), args.supplemental_run.resolve()
    if any(ROOT == source or ROOT.is_relative_to(source) for source in [PACKAGE, E1, E2]):
        raise ValueError('Output must remain outside all immutable source directories.')
    ROOT.mkdir(parents=True, exist_ok=True)
    archive_hash = sha(ARCHIVE)
    assert archive_hash == 'af2540a08c05170072b5a5744b9bf6448966486e45abe6b7b96aac7f1bc04d01'
    manifest = json.loads((E1 / 'manifest.json').read_bytes())
    cfg = manifest['config']
    source_paths = {
        'E1_replay': E1 / 'tables/replay.csv', 'E1_outcomes': E1 / 'tables/evaluation_outcomes.csv',
        'E2_default_replay': E2 / 'tables/default_cts_replay.csv',
        'E2_constant_replay': E2 / 'tables/constant_features_cts_replay.csv',
    }
    for label, path in source_paths.items():
        source_root = E1 if label.startswith('E1') else E2
        source_manifest = json.loads((source_root / 'manifest.json').read_bytes())
        assert sha(path) == source_manifest['files'][path.relative_to(source_root).as_posix()]
    record('archive_and_original_saved_sources', {'zip_sha256': archive_hash,
           'source_sha256': {label: sha(path) for label, path in source_paths.items()}})

    dialogues = {'E1': read('sources/E1/e1/episode_metrics.csv'),
                 'Qwen': read('sources/Qwen/full_dialogues.csv')}
    raw_replay = pd.read_csv(source_paths['E1_replay'])
    original_d = raw_replay.groupby(['scenario', 'seed', 'method', 'alg_seed'])[METRICS].mean()
    original_d = original_d.groupby(['scenario', 'seed', 'method']).mean()
    compare(dialogues['E1'].set_index(['scenario', 'seed', 'method']).sort_index()[METRICS], original_d.sort_index())
    primary = read('tables/figure_F1_primary_effects.csv')
    reconstructed = []
    for study, frame in dialogues.items():
        rng = np.random.default_rng(cfg['bootstrap_seed'])
        for scenario in SCENES:
            ref = BASELINES[scenario] if study == 'E1' else 'RuleRouter'
            delta = diff(frame, scenario, 'LaplaceCTS', ref, 'utility')
            assert len(delta) == 30
            sampled = delta[rng.integers(0, 30, size=(2000, 30))].mean(axis=1)
            low, high = np.quantile(sampled, [.0125, .9875])
            row = primary[primary.study.eq(study) & primary.scenario.eq(scenario)].iloc[0]
            assert row.reference == ref and row.n == 30 and row.confidence == .975
            compare([row.effect, row.ci_low, row.ci_high], [delta.mean(), low, high])
            reconstructed.append({'study': study, 'scenario': scenario, 'reference': ref,
                                  'effect': float(delta.mean()), 'low_97_5': low, 'high_97_5': high})
            if study == 'E1':
                # Published E1 consumes a TS bootstrap after CTS in each scenario.
                rng.integers(0, 30, size=(2000, 30))
    record('F1_primary_references_and_97_5_intervals', {'rows': reconstructed, 'independent_unit': 'dialogue',
           'algorithm_seeds_averaged': True, 'E1_dialogue_means_rebuilt_from_raw_replay': True})

    f2 = read('tables/figure_F2_accuracy_cost.csv')
    f3 = read('tables/figure_F3_decomposition.csv')
    errors = []
    for study, frame in dialogues.items():
        means = frame.groupby(['scenario', 'method'])[METRICS].mean().sort_index()
        actual = f2[f2.study.eq(study)].set_index(['scenario', 'method']).sort_index()
        assert len(actual) == 14 and actual.index.equals(means.index)
        errors.append(compare(actual[METRICS], means, atol=2e-6))
        compare(actual.accuracy_percent, actual.y * 100)
        compare(actual.utility, actual.y - .5 * actual.cost / 512)
        for row in f3[f3.study.eq(study)].itertuples():
            assert row.reference == BASELINES[row.scenario] and row.confidence == .95 and row.n == 30
            dy = diff(frame, row.scenario, 'LaplaceCTS', row.reference, 'y').mean()
            dc = diff(frame, row.scenario, 'LaplaceCTS', row.reference, 'cost').mean()
            du = diff(frame, row.scenario, 'LaplaceCTS', row.reference, 'utility').mean()
            compare([row.accuracy_component, row.cost_component, row.effect], [dy, -.5 * dc / 512, du])
            compare([row.effect], [row.accuracy_component + row.cost_component])
    record('F2_F3_means_decomposition_and_units', {'method_rows': len(f2), 'decomposition_rows': len(f3),
           'formula': 'delta U = delta accuracy - 0.5 * delta input proxy / 512',
           'maximum_mean_rounding_error': max(errors), 'F3_intervals': '95%, distinct from F1 97.5%'})

    e2dialogues = read('sources/E1/e2/episode_metrics.csv')
    e2effects = read('sources/E1/e2/variant_effects.csv')
    f4 = read('tables/figure_F4_E2_ablation.csv')
    rng = np.random.default_rng(cfg['bootstrap_seed'])
    maximum_error = 0.
    for (scenario, method), group in e2dialogues.groupby(['scenario', 'method'], sort=True):
        indices = rng.integers(0, 30, size=(2000, 30))
        for metric in METRICS:
            wide = group.pivot(index='seed', columns='variant', values=metric).sort_index()
            delta = (wide['default'] - wide.constant_features).to_numpy()
            low, high = np.quantile(delta[indices].mean(axis=1), [.025, .975])
            row = e2effects[e2effects.scenario.eq(scenario) & e2effects.method.eq(method)
                            & e2effects.metric.eq(metric)].iloc[0]
            assert row.direction == 'default_minus_variant' and row.n == 30 and row.n_total == 30
            maximum_error = max(maximum_error, compare([row.effect, row.low, row.high], [delta.mean(), low, high]))
    for row in f4.itertuples():
        multiplier = 100 if row.metric in ['y', 'coverage', 'outdated'] else 1
        compare([row.display_effect, row.display_low, row.display_high],
                np.array([row.effect, row.low, row.high]) * multiplier)
    record('F4_E2_independent_95_interval_reconstruction', {'all_effect_rows': len(e2effects),
           'figure_rows': len(f4), 'maximum_absolute_error': maximum_error,
           'direction': 'full/default minus constant features',
           'positive_cost_or_outdated_is_not_improvement': True})

    # Rebuild E3 phase and cumulative intervals from frozen original E1 replay.
    points = raw_replay.groupby(['scenario', 'seed', 't', 'method'])[METRICS].mean().reset_index()
    points['phase'] = np.where(points.t < 150, 'pre', 'post')
    phase = points.groupby(['scenario', 'seed', 'method', 'phase'])[METRICS].mean().reset_index()
    e3phase = read('sources/E1/e3/phase_effects.csv')
    rng = np.random.default_rng(cfg['bootstrap_seed'])
    phase_error = 0.
    for key, rows in e3phase.groupby(['scenario', 'comparison', 'reference', 'phase'], sort=True):
        scenario, comparison, ref, segment = key
        subset = phase[phase.scenario.eq(scenario) & phase.phase.eq(segment)]
        values = np.column_stack([diff(subset, scenario, 'LaplaceCTS', ref, metric) for metric in METRICS])
        draws = values[rng.integers(0, 30, size=(2000, 30))].mean(axis=1)
        low, high = np.quantile(draws, [.025, .975], axis=0)
        for i, metric in enumerate(METRICS):
            row = rows[rows.metric.eq(metric)].iloc[0]
            phase_error = max(phase_error, compare([row.effect, row.low, row.high],
                                                   [values[:, i].mean(), low[i], high[i]]))
    a1 = read('tables/figure_A1_phase_effects.csv')
    assert a1[a1.study.eq('Qwen')][['low', 'high', 'confidence']].isna().all().all()
    temporal = read('tables/figure_A6_E1_cumulative.csv')
    rng = np.random.default_rng(cfg['bootstrap_seed'])
    cumulative_error = 0.
    for (scenario, comparison, ref), rows in temporal.groupby(['scenario', 'comparison', 'reference'], sort=True):
        subset = points[points.scenario.eq(scenario)]
        wide = subset.pivot(index=['seed', 't'], columns='method', values='utility').sort_index()
        differences = (wide.LaplaceCTS - wide[ref]).groupby(level='seed').cumsum()
        values = differences.unstack('t').sort_index().to_numpy()
        weights = rng.multinomial(30, np.full(30, 1/30), size=2000) / 30
        low, high = np.quantile(weights @ values, [.025, .975], axis=0)
        ordered = rows.sort_values('t')
        cumulative_error = max(cumulative_error, compare(ordered[['effect', 'low', 'high']].to_numpy(),
                                  np.column_stack([values.mean(axis=0), low, high])))
    assert temporal.confidence.eq(.95).all() and temporal.simultaneous.eq(False).all()
    assert temporal.interval_scope.eq('pointwise').all()
    record('A1_A6_saved_E1_phase_and_pointwise_intervals', {'E1_phase_rows_rebuilt': len(e3phase),
           'cumulative_rows_rebuilt': len(temporal), 'phase_max_error': phase_error,
           'cumulative_max_error': cumulative_error, 'Qwen_phase_intervals_absent': True,
           'simultaneous_band': False, 'theoretical_regret': False})

    # Equal dialogue averaging for both variants, including zero selected arms.
    outcomes = pd.read_csv(source_paths['E1_outcomes'])
    meta = outcomes[['scenario', 'seed', 't', 'qtype']].drop_duplicates()
    a2 = read('tables/figure_A2_E2_query_selection.csv')
    query_error = 0.
    for variant, path in [('default', source_paths['E2_default_replay']),
                          ('constant_features', source_paths['E2_constant_replay'])]:
        selected = pd.read_csv(path).merge(meta, on=['scenario', 'seed', 't'], validate='many_to_one')
        counts = selected.groupby(['scenario', 'seed', 'method', 'qtype', 'arm']).size().unstack('arm', fill_value=0)
        counts = counts.reindex(columns=ARMS, fill_value=0)
        shares = counts.div(counts.sum(axis=1), axis=0).groupby(['scenario', 'method', 'qtype']).mean()
        for row in a2[a2.variant.eq(variant)].itertuples():
            query_error = max(query_error, compare([row.share], [shares.loc[(row.scenario, row.method, row.qtype), row.arm]]))
            assert row.n == 30 and row.n_total == 30
    a3 = read('tables/figure_A3_Qwen_routing.csv')
    totals = a3.groupby(['scenario', 'phase', 'method']).selections.sum()
    assert totals.eq(9000).all() and a3.n_dialogues.eq(30).all() and a3.selections_per_group.eq(9000).all()
    compare(a3.share, a3.selections / 9000)
    record('A2_A3_selection_denominators', {'A2_rows_rebuilt_from_saved_E2_replay': len(a2),
           'A2_maximum_error': query_error, 'A2_weighting': 'equal means of 30 dialogue-specific shares',
           'A3_groups': len(totals), 'A3_selections_per_group': 9000,
           'A3_formula': '30 dialogues * 150 questions * 2 algorithm seeds',
           'A3_independent_dialogues_per_scenario': 30,
           'A3_equal_dialogue_weighting_equivalent_because_each_dialogue_same_denominator': True,
           'Qwen_raw_policy_choices_recomputed': False})

    a4 = read('tables/figure_A4_Qwen_answer_status.csv')
    a5 = read('tables/figure_A5_Qwen_API_cost.csv')
    execution = json.loads((PACKAGE / 'sources/Qwen/full_execution_summary.json').read_bytes())
    assert a4.groupby(['scenario', 'arm'])['count'].sum().eq(9000).all()
    compare(a4.share, a4['count'] / 9000)
    assert set(a4.status) == {'correct', 'outdated', 'unknown', 'other'}
    for (scenario, arm), group in a4.groupby(['scenario', 'arm']):
        rate = group.loc[group.status.eq('correct'), 'count'].iloc[0] / 9000
        frame = dialogues['Qwen']
        expected = frame[frame.scenario.eq(scenario) & frame.method.eq(arm)].y.mean()
        compare([rate], [expected])
    assert len(a5) == 50 and a5.groupby('scenario').size().eq(25).all()
    assert a5.groupby('scenario').seed.nunique().eq(2).all()
    assert a5.successes.eq(4).all() and a5.usable_usage.eq(4).all()
    pilot_cost = float(a5.charged_cny.sum())
    compare([pilot_cost], [float(execution['prior_spend_upper_cny'])], atol=1e-12)
    compare([float(execution['spend_upper_cny'])],
            [pilot_cost + float(execution['confirmed_usage_cny']) + float(execution['reserved_unknown_cny'])], atol=1e-12)
    record('A4_A5_answer_status_and_API_cost', {'answer_categories_are_scoring_not_request_success': True,
           'status_counts': a4.groupby('status')['count'].sum().astype(int).to_dict(),
           'full_successful_requests': execution['success_count'], 'full_attempts': execution['attempt_count'],
           'pilot_questions': 50, 'pilot_questions_per_scenario': 25,
           'pilot_dialogues_per_scenario': 2, 'pilot_calls': int(a5.successes.sum()),
           'pilot_total_cny': pilot_cost, 'full_confirmed_cny': float(execution['confirmed_usage_cny']),
           'total_spend_upper_cny': float(execution['spend_upper_cny']),
           'proxy_cost_is_not_provider_token_or_cny': True,
           'provider_billing_independently_queried': False})

    receipt = {'date': '2026-12-06', 'status': 'machine_numeric_review_passed',
               'command': [sys.executable, *sys.argv],
               'scope': 'Original M5 E1/Qwen package; separate from new balanced-window extension.',
               'reviewer': 'Codex-assisted M4 technical review; no member signature',
               'new_api_calls': 0, 'new_policy_runs': 0, 'Qwen_rerun': False, 'human_acceptance': False,
               'checks': CHECKS,
               'limitations': ['No manual member sign-off.',
                              'Qwen saved compact metrics checked without raw-response regrading or provider billing query.',
                              'E1 saved replay used to rebuild statistics; this does not independently re-audit every original answer.',
                              'Package interval checks extended here to independently reconstruct saved E2/E3 intervals.']}
    (ROOT / 'numeric_review.json').write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding='utf-8')
    print('ALL INDEPENDENT NUMERIC CHECKS PASSED', flush=True)


if __name__ == '__main__':
    main()

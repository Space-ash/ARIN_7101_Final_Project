"""Run frozen E1 policies on a prespecified, balanced synthetic task.

This runner makes no model/API calls. Structural task labels are never supplied
to either policy. The published notebook supplies context selection, answering,
correctness, cost, utility and the unchanged policy implementation.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
import hashlib
from itertools import product
import json
import importlib.metadata
from pathlib import Path
import platform
import sys
from time import perf_counter

import numpy as np
import pandas as pd

from m4_balanced_task import audit_balanced, generate_balanced


ARMS = ('recent_short', 'recent_long', 'tfidf', 'resolved_tfidf')
METHODS = ('LaplaceCTS', 'RuleRouter')
METRICS = ['y', 'cost', 'utility', 'coverage', 'outdated']
KEYS = ['scenario', 'seed', 't']
REPLAY_KEYS = [*KEYS, 'method', 'alg_seed']
REPLAY_FIELDS = [*REPLAY_KEYS, 'arm', *METRICS]
LABELS = ['window', 'cue', 'conflict', 'group', 'block', 'age']
WINDOWS = ('short', 'long_only', 'beyond_long')
CUES = ('pronoun', 'explicit')
CONFLICTS = ('none', 'updated')
_NS = _CFG = _PLAN = None


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write('\n')


def frozen_inputs(source, plan):
    expected = {
        'source_manifest_sha256': source / 'manifest.json',
        'source_frozen_config_sha256': source / 'config/frozen_config.json',
        'notebook_sha256': source / 'config/notebook_snapshot.ipynb',
    }
    for key, path in expected.items():
        if digest(path) != plan[key]:
            raise ValueError(f'Frozen E1 source hash mismatch: {key}')
    manifest = json.loads(expected['source_manifest_sha256'].read_bytes())
    if manifest['mode'] != 'formal' or manifest['run_id'] != plan['source_run']:
        raise ValueError('Expected the published formal E1 source run.')
    cfg = manifest['config']
    if cfg['T'] != plan['turns'] or cfg['algorithm_seeds'] != plan['algorithm_seeds']:
        raise ValueError('Turns and algorithm seeds must match the frozen source.')
    seeds = plan['dialogue_seeds']
    if not seeds or any(type(seed) is not int or seed < 0 for seed in seeds) or len(set(seeds)) != len(seeds):
        raise ValueError('Dialogue seeds must be distinct nonnegative integers.')
    if plan['turns'] != plan['blocks'] * plan['block_turns'] or plan['block_turns'] % 12:
        raise ValueError('Every block must contain equal counts in the 12 structural cells.')
    if not isinstance(plan.get('scenario'), str) or not plan['scenario'].startswith('balanced'):
        raise ValueError('The new task requires a distinct balanced scenario name.')
    return cfg, expected['notebook_sha256'], expected


def initialize(notebook, cfg, plan, project_root):
    global _NS, _CFG, _PLAN
    sys.path.insert(0, str(Path(project_root) / 'scripts'))
    from m4_variants import load_namespace
    _NS = load_namespace(notebook)
    _CFG, _PLAN = cfg, plan
    if tuple(_NS['ARMS']) != ARMS:
        raise ValueError('Frozen arm order differs from the replay tensor.')


def replay_cached(outcomes):
    ordered = outcomes.set_index(['t', 'arm']).loc[
        pd.MultiIndex.from_product([range(_CFG['T']), ARMS])]
    scenario, seed = outcomes[['scenario', 'seed']].iloc[0]
    questions = ordered.question.to_numpy()[::len(ARMS)]
    values = ordered[METRICS].to_numpy(dtype=float).reshape(_CFG['T'], len(ARMS), len(METRICS))
    costs = values[:, :, METRICS.index('cost')].copy()
    records = []
    for method, alg_seed in product(METHODS, _CFG['algorithm_seeds']):
        selector = _NS['Selector'](method, alg_seed, _CFG)
        for turn, question in enumerate(questions):
            arm = selector.choose(question, costs[turn])
            result = values[turn, arm]
            selector.update(arm, int(result[0]), question)
            records.append((scenario, int(seed), turn, method, alg_seed, ARMS[arm], *result))
    return pd.DataFrame(records, columns=REPLAY_FIELDS)


def simulate(seed):
    started = perf_counter()
    episode = generate_balanced(seed, _PLAN, _NS, _CFG)
    audit = audit_balanced(episode, _PLAN, _NS, _CFG)
    if not audit['passed'] or audit['question_count'] != _CFG['T']:
        raise ValueError(f'Balanced task audit failed for {seed}: {audit.get("errors")}')
    outcomes = _NS['evaluate_episode'](episode, _CFG)
    replay = replay_cached(outcomes)
    parity_rows = 0
    if seed == _PLAN['dialogue_seeds'][0]:
        original = pd.concat([
            _NS['replay_episode'](outcomes, method, alg_seed, _CFG)
            for method, alg_seed in product(METHODS, _CFG['algorithm_seeds'])
        ], ignore_index=True)
        pd.testing.assert_frame_equal(replay, original[REPLAY_FIELDS], check_dtype=False, check_exact=True)
        parity_rows = len(original)
    return episode, audit, outcomes, replay, {
        'seed': seed, 'seconds': perf_counter() - started, 'parity_rows': parity_rows,
    }


def validate_results(episodes, outcomes, replay, cfg, plan):
    metadata = pd.DataFrame([
        dict(scenario=episode['scenario'], seed=episode['seed'], t=probe['t'],
             **{field: probe[field] for field in LABELS})
        for episode in episodes for probe in episode['probes']
    ])
    expected_points = set(product([plan['scenario']], plan['dialogue_seeds'], range(cfg['T'])))
    if metadata.duplicated(KEYS).any() or set(metadata[KEYS].itertuples(index=False, name=None)) != expected_points:
        raise ValueError('Missing or duplicated question metadata.')
    if metadata[LABELS].isna().any().any():
        raise ValueError('Missing structural metadata.')
    if not metadata.group.eq(metadata.window + '__' + metadata.cue).all():
        raise ValueError('Group labels disagree with window and cue.')
    if not metadata.block.eq(metadata.t // plan['block_turns'] + 1).all():
        raise ValueError('Block labels disagree with turn number.')
    full_cells = pd.MultiIndex.from_product(
        [plan['dialogue_seeds'], range(1, plan['blocks'] + 1), WINDOWS, CUES, CONFLICTS],
        names=['seed', 'block', 'window', 'cue', 'conflict'])
    counts = metadata.groupby(full_cells.names).size().reindex(full_cells, fill_value=0)
    if not counts.eq(plan['block_turns'] // 12).all() or counts.sum() != len(metadata):
        raise ValueError('The full block-by-window-by-cue-by-conflict grid is not balanced.')
    outcome_keys = [*KEYS, 'arm']
    expected_outcomes = {(*point, arm) for point in expected_points for arm in ARMS}
    if outcomes.duplicated(outcome_keys).any() or set(outcomes[outcome_keys].itertuples(index=False, name=None)) != expected_outcomes:
        raise ValueError('Missing or duplicated four-arm outcomes.')
    expected_replay = {(*point, method, alg) for point in expected_points
                       for method, alg in product(METHODS, cfg['algorithm_seeds'])}
    if replay.duplicated(REPLAY_KEYS).any() or set(replay[REPLAY_KEYS].itertuples(index=False, name=None)) != expected_replay:
        raise ValueError('Missing or duplicated policy/algorithm-seed replay rows.')
    for frame in (outcomes, replay):
        if not np.isfinite(frame[METRICS].to_numpy(dtype=float)).all() or (frame.cost < 0).any():
            raise ValueError('Invalid numerical metric.')
        for field in ['y', 'coverage', 'outdated']:
            if not frame[field].isin([0, 1]).all():
                raise ValueError(f'Nonbinary {field}.')
        np.testing.assert_allclose(frame.utility, frame.y - cfg['lambda'] * frame.cost / cfg['cost_reference'],
                                   rtol=0, atol=1e-12)
    linked = replay.merge(outcomes[outcome_keys + METRICS], on=outcome_keys,
                          how='left', validate='many_to_one', suffixes=('', '_outcome'))
    for metric in METRICS:
        np.testing.assert_array_equal(linked[metric], linked[metric + '_outcome'])
    coverage = outcomes.pivot(index=KEYS, columns='arm', values='coverage').reset_index()
    coverage['derived_window'] = np.select(
        [coverage.recent_short.eq(1), coverage.recent_long.eq(1)], ['short', 'long_only'], default='beyond_long')
    checked = metadata.merge(coverage, on=KEYS, validate='one_to_one')
    if not checked.window.eq(checked.derived_window).all() or (checked.recent_short > checked.recent_long).any():
        raise ValueError('Intended structural windows do not match frozen coverage.')
    labelled_replay = replay.merge(metadata, on=KEYS, validate='many_to_one')
    router = labelled_replay[labelled_replay.method.eq('RuleRouter')]
    np.testing.assert_array_equal(router.arm, np.where(router.cue.eq('pronoun'), 'recent_short', 'resolved_tfidf'))
    labelled_outcomes = outcomes.merge(metadata, on=KEYS, validate='many_to_one')
    return metadata, labelled_outcomes, labelled_replay, counts.reset_index(name='questions')


def write_gzip_csv(path, frame):
    with Path(path).open('xb') as raw, gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as stream:
        stream.write(frame.to_csv(index=False, lineterminator='\n').encode('utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-run', type=Path, required=True)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=4, choices=range(1, 9))
    parser.add_argument('--project-root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--seed-audit', type=Path)
    parser.add_argument('--benchmark-seed', type=int,
                        help='Audit and replay one planned dialogue in memory; write no run artifacts.')
    args = parser.parse_args()
    source, output = args.source_run.resolve(), args.output.resolve()
    plan_path, project = args.plan.resolve(), args.project_root.resolve()
    plan = json.loads(plan_path.read_bytes())
    cfg, notebook, source_paths = frozen_inputs(source, plan)
    seed_audit = None
    if args.seed_audit:
        seed_audit = json.loads(args.seed_audit.read_bytes())
        if seed_audit['collisions'] or seed_audit['dialogue_seeds'] != plan['dialogue_seeds']:
            raise ValueError('Seed audit does not certify the planned fresh dialogue seeds.')
    if args.benchmark_seed is not None:
        if args.benchmark_seed not in plan['dialogue_seeds']:
            raise ValueError('Benchmark seed must belong to the frozen plan.')
        initialize(notebook, cfg, plan, project)
        episode, audit, outcomes, replay, timing = simulate(args.benchmark_seed)
        validate_results([episode], outcomes, replay, cfg, dict(plan, dialogue_seeds=[args.benchmark_seed]))
        print(json.dumps(dict(timing, truth_passed=audit['passed'], questions=len(episode['probes']),
                              four_arm_rows=len(outcomes), replay_rows=len(replay), files_written=0)), flush=True)
        return
    if output.exists() and any(output.iterdir()):
        raise FileExistsError('Output must be new or empty; completed or partial runs are never overwritten.')
    code_paths = {
        'runner': Path(__file__).resolve(),
        'generator': Path(__file__).with_name('m4_balanced_task.py').resolve(),
        'notebook_loader': project / 'scripts/m4_variants.py',
        'loader_analysis_dependency': project / 'scripts/m4_analysis.py',
    }
    code_hashes = {name: digest(path) for name, path in code_paths.items()}
    plan_hash = digest(plan_path)
    output.mkdir(parents=True, exist_ok=True)
    for folder in ['data', 'tables', 'audit', 'config/code', 'reports', 'figures']:
        (output / folder).mkdir(parents=True, exist_ok=False)
    write_json(output / 'config/plan.json', plan)
    write_json(output / 'config/frozen_config.json', cfg)
    with (output / 'config/notebook_snapshot.ipynb').open('xb') as stream:
        stream.write(notebook.read_bytes())
    for name, code_path in code_paths.items():
        with (output / 'config/code' / code_path.name).open('xb') as stream:
            stream.write(code_path.read_bytes())
    environment = {
        'python': sys.version, 'platform': platform.platform(),
        'packages': {name: importlib.metadata.version(name) for name in ['numpy', 'pandas', 'scipy', 'scikit-learn']},
    }
    write_json(output / 'config/environment.json', environment)
    if seed_audit is not None:
        write_json(output / 'config/seed_audit.json', seed_audit)
    print(f'Frozen inputs verified. Running {len(plan["dialogue_seeds"])} balanced dialogues.', flush=True)
    started = perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers, initializer=initialize,
                             initargs=(notebook, cfg, plan, project)) as pool:
        results = []
        for index, result in enumerate(pool.map(simulate, plan['dialogue_seeds']), start=1):
            results.append(result)
            print(f'{index}/{len(plan["dialogue_seeds"])} dialogues audited and replayed', flush=True)
    episodes, audits, outcome_parts, replay_parts, timings = zip(*results, strict=True)
    outcomes, replay = pd.concat(outcome_parts, ignore_index=True), pd.concat(replay_parts, ignore_index=True)
    metadata, outcomes, replay, counts = validate_results(episodes, outcomes, replay, cfg, plan)
    if digest(plan_path) != plan_hash or any(digest(path) != code_hashes[name] for name, path in code_paths.items()):
        raise ValueError('Plan or implementation changed while the experiment was running.')
    if any(digest(path) != plan[key] for key, path in source_paths.items()):
        raise ValueError('Frozen source changed while the experiment was running.')
    write_gzip_csv(output / 'tables/outcomes.csv.gz', outcomes)
    write_gzip_csv(output / 'tables/replay.csv.gz', replay)
    with (output / 'data/dialogues.jsonl.gz').open('xb') as raw, gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as stream:
        for episode in episodes:
            stream.write((json.dumps(episode, ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8'))
    write_json(output / 'audit/truth_audit.json', list(audits))
    with (output / 'tables/cell_counts.csv').open('x', encoding='utf-8', newline='') as stream:
        counts.to_csv(stream, index=False, lineterminator='\n')
    names = sorted(str(path.relative_to(output)).replace('\\', '/')
                   for path in output.rglob('*') if path.is_file())
    verification = {
        'run_id': plan['run_id'], 'passed': True, 'plan_sha256': plan_hash,
        'source_manifest_sha256': plan['source_manifest_sha256'],
        'notebook_sha256': plan['notebook_sha256'], 'code_sha256': code_hashes,
        'truth_audits_passed': len(audits), 'truth_questions': len(metadata),
        'four_arm_rows': len(outcomes), 'replay_rows': len(replay),
        'notebook_parity_checked_rows': sum(item['parity_rows'] for item in timings),
        'structural_cell_count': len(counts), 'questions_per_block_cell': plan['block_turns'] // 12,
        'structural_labels_use_correctness': False, 'new_api_calls': 0,
        'elapsed_seconds': perf_counter() - started, 'dialogue_timings': list(timings),
        'files': {name: digest(output / name) for name in names},
    }
    write_json(output / 'audit/verification.json', verification)
    names.append('audit/verification.json')
    write_json(output / 'manifest.json', {
        'run_id': plan['run_id'], 'mode': plan.get('mode', 'development'),
        'status': 'computed_pending_review',
        'scope': 'Exploratory balanced synthetic task with frozen E1 policies and no API calls.',
        'config': cfg, 'plan_sha256': plan_hash, 'code_sha256': code_hashes,
        'source_run': plan['source_run'], 'source_manifest_sha256': plan['source_manifest_sha256'],
        'dialogue_seeds': plan['dialogue_seeds'], 'algorithm_seeds': cfg['algorithm_seeds'],
        'methods': list(METHODS), 'arms': list(ARMS), 'environment': environment,
        'scale': {'dialogues': len(episodes), 'questions': len(metadata),
                  'four_arm_rows': len(outcomes), 'replay_rows': len(replay)},
        'review': {'automatic_truth_audit': 'passed', 'member_acceptance': 'pending',
                   'formal_registry_modified': False},
        'files': {name: digest(output / name) for name in names},
    })
    print(f'Validated {len(metadata)} questions, {len(outcomes)} arm rows and {len(replay)} replay rows.', flush=True)


if __name__ == '__main__':
    main()

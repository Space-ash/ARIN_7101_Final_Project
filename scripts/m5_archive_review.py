"""Offline M5 receipt and row-level review of the three pinned M4 archives.

Reads ZIP members as data; never imports archived code, generates experiments,
calls an API, or records a human signature. Full statistical signoff remains M3's.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import gzip
import hashlib
from io import BytesIO
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import platform
import re
import zipfile

import numpy as np
import pandas as pd

ARMS = ('recent_short', 'recent_long', 'tfidf', 'resolved_tfidf')
METHODS = ARMS + ('TS', 'LaplaceCTS', 'RuleRouter')
METRICS = ['y', 'cost', 'utility', 'coverage', 'outdated']
KEYS = ['scenario', 'seed', 't']
ALIASES = {'dataset': 'dataset', 'data source': 'dataset',
           'language': 'language', 'coding language': 'language',
           'metric': 'metric', 'evaluation measure': 'metric',
           'deadline': 'deadline', 'due date': 'deadline'}
FACT = re.compile(r'^For project (P\d+): the (.+?) is (V\d+)\.')
FOCUS = re.compile(r'^Focus is project (P\d+)\.')
QUESTION = re.compile(r'^What is (its|P\d+) current (.+)\?$')


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def safe_member(name):
    parts = PurePosixPath(name).parts
    require(bool(parts) and not name.startswith('/') and '\\' not in name
            and not PureWindowsPath(name).drive and '..' not in parts
            and all(':' not in p for p in parts), 'Unsafe ZIP/member path: ' + name)
    return name


class Archive:
    def __init__(self, path, expected):
        self.path = Path(path)
        require(sha(path) == expected['sha256'], 'ZIP checksum mismatch: ' + self.path.name)
        self.zip = zipfile.ZipFile(path)
        try:
            self.hashes = {}
            for entry in self.zip.infolist():
                safe_member(entry.filename)
                require((entry.external_attr >> 16) & 0o170000 != 0o120000, 'ZIP symlink')
                if entry.is_dir():
                    continue
                require(entry.filename not in self.hashes, 'Duplicate ZIP member')
                # Streaming also verifies the ZIP CRC, including large Qwen request files.
                with self.zip.open(entry) as stream:
                    self.hashes[entry.filename] = hashlib.file_digest(stream, 'sha256').hexdigest()
            name = expected['manifest']
            if expected.get('manifest_sha256'):
                require(self.hashes[name] == expected['manifest_sha256'], 'Manifest checksum mismatch')
            self.bound_count = self.check_manifest(name)
            self.receipt = dict(name=self.path.name, sha256=expected['sha256'],
                                bytes=self.path.stat().st_size, zip_files=len(self.hashes),
                                crc='passed', manifest=name, manifest_sha256=self.hashes[name],
                                manifest_bound_files=self.bound_count,
                                download_url=expected['download_url'])
        except BaseException:
            self.zip.close()
            raise

    def close(self):
        self.zip.close()

    def raw(self, name):
        return self.zip.read(safe_member(name))

    def json(self, name):
        return json.loads(self.raw(name))

    def csv(self, name):
        raw = self.raw(name)
        return pd.read_csv(BytesIO(gzip.decompress(raw) if name.endswith('.gz') else raw))

    def check_manifest(self, name):
        obj = self.json(name)
        files = obj.get('files', obj)
        require(isinstance(files, dict) and files, 'Empty manifest')
        prefix = str(PurePosixPath(name).parent)
        prefix = '' if prefix == '.' else prefix + '/'
        for relative, spec in files.items():
            safe_member(relative)
            expected = spec['sha256'] if isinstance(spec, dict) else spec
            member = prefix + relative
            require(self.hashes.get(member) == expected, 'Member hash mismatch: ' + member)
            if isinstance(spec, dict) and 'bytes' in spec:
                require(self.zip.getinfo(member).file_size == spec['bytes'], 'Member size mismatch')
        return len(files)


def table_equal(actual, expected, keys, columns, label):
    require(not actual.duplicated(keys).any() and not expected.duplicated(keys).any(), label + ': duplicate keys')
    try:
        pd.testing.assert_frame_equal(actual[keys + columns].sort_values(keys).reset_index(drop=True),
                                      expected[keys + columns].sort_values(keys).reset_index(drop=True),
                                      check_dtype=False, check_exact=False, rtol=0, atol=1e-12)
    except AssertionError as exc:
        raise ValueError(label + ': keyed values differ\n' + str(exc)) from exc


def reconstruct_truth(episodes, turns):
    """Parse visible facts and focus directly, independently of M1/M2 functions."""
    rows = []
    for episode in episodes:
        history, probes = episode['history'], episode['probes']
        require([m['id'] for m in history] == list(range(len(history))), 'History ID grid')
        require([p['t'] for p in probes] == list(range(turns)), 'Probe time grid')
        cursor, focus, facts, versions = 0, None, {}, {}
        for probe in probes:
            rowkey = (episode['scenario'], episode['seed'], probe['t'])
            end = probe['end']
            require(type(end) is int and cursor <= end <= len(history), 'Invalid public prefix: ' + str(rowkey))
            while cursor < end:
                text = history[cursor]['text']
                fact, focused = FACT.match(text), FOCUS.match(text)
                if fact:
                    project, label, value = fact.groups()
                    require(label in ALIASES, 'Unknown fact attribute')
                    key = (project, ALIASES[label])
                    earlier = versions.setdefault(key, [])
                    if value not in earlier:
                        earlier.append(value)
                    facts[key] = (value, cursor)
                elif focused:
                    focus = focused.group(1)
                else:
                    require(text == 'The next meeting will review progress and remaining questions.', 'Unknown history template')
                cursor += 1
            parsed = QUESTION.fullmatch(probe['question'])
            require(parsed is not None and parsed.group(2) in ALIASES, 'Unknown question template')
            target = focus if parsed.group(1) == 'its' else parsed.group(1)
            key = (target, ALIASES[parsed.group(2)])
            require(key in facts, 'No visible fact: ' + str(rowkey))
            gold, evidence = facts[key]
            old = versions[key][:-1]
            require((gold, evidence, old) == (probe['gold'], probe['evidence'], probe['old_values']),
                    'Public-prefix truth differs: ' + str(rowkey))
            rows.append(dict(scenario=episode['scenario'], seed=episode['seed'], t=probe['t'],
                             question=probe['question'], qtype=probe['qtype'], state=probe['state'],
                             end=end, gold=gold, evidence=evidence, old_values=json.dumps(old),
                             project=target, attribute=key[1]))
    frame = pd.DataFrame(rows)
    require(not frame.duplicated(KEYS).any(), 'Duplicate question identities')
    return frame


def check_outcomes(outcomes, truth, cfg):
    expected = pd.MultiIndex.from_tuples([(*key, arm) for key in truth[KEYS].itertuples(index=False, name=None)
                                         for arm in ARMS], names=KEYS + ['arm'])
    require(not outcomes.duplicated(KEYS + ['arm']).any(), 'Duplicate four-arm key')
    require(set(outcomes.set_index(KEYS + ['arm']).index) == set(expected), 'Four-arm grid differs')
    joined = outcomes.merge(truth[KEYS + ['question', 'qtype', 'state']], on=KEYS,
                            how='left', suffixes=('', '_truth'), validate='many_to_one')
    for field in ['question', 'qtype', 'state']:
        require(joined[field].eq(joined[field + '_truth']).all(), 'Question metadata differs: ' + field)
    require(np.isfinite(outcomes[METRICS]).all().all(), 'Nonfinite outcomes')
    require(outcomes[['y', 'coverage', 'outdated']].isin([0, 1]).all().all() and outcomes.cost.ge(0).all(), 'Invalid outcome units')
    require(np.allclose(outcomes.utility, outcomes.y-cfg['lambda']*outcomes.cost/cfg['cost_reference'], rtol=0, atol=1e-12), 'Outcome utility formula')


def check_selected(replay, outcomes, cfg, methods=METHODS):
    keys = KEYS + ['method', 'alg_seed']
    require(not replay.duplicated(keys).any(), 'Duplicate replay key')
    questions = outcomes[KEYS].drop_duplicates()
    expected = {(*key, method, alg) for key in questions.itertuples(index=False, name=None)
                for method in methods for alg in cfg['algorithm_seeds']}
    require(set(replay[keys].itertuples(index=False, name=None)) == expected, 'Replay grid differs')
    require(replay.arm.isin(ARMS).all(), 'Unknown selected arm')
    fixed = replay.method.isin(ARMS)
    require(replay.loc[fixed, 'arm'].eq(replay.loc[fixed, 'method']).all(), 'Fixed method changed its arm')
    joined = replay.merge(outcomes[KEYS + ['arm'] + METRICS], on=KEYS + ['arm'],
                          how='left', suffixes=('', '_source'), validate='many_to_one')
    errors = {}
    for metric in METRICS:
        difference = (joined[metric] - joined[metric + '_source']).abs()
        bad = difference.isna() | difference.gt(1e-12)
        require(not bad.any(), f'Selected result mismatch ({metric}): ' + str(joined.loc[bad, keys].head(3).to_dict('records')))
        errors[metric] = float(difference.max())
    return errors


def dialogue_means(replay, extra=()):
    keys = ['scenario', 'seed', 'method', *extra]
    return replay.groupby(keys + ['alg_seed'])[METRICS].mean().groupby(keys).mean().reset_index()


def query_shares(replay, truth):
    chosen = replay.merge(truth[KEYS + ['qtype']], on=KEYS, validate='many_to_one')
    keys = ['scenario', 'seed', 'method', 'alg_seed', 'qtype']
    counts = chosen.groupby(keys + ['arm']).size().unstack('arm', fill_value=0).reindex(columns=ARMS, fill_value=0)
    shares = counts.div(counts.sum(axis=1), axis=0).stack().rename('share').reset_index()
    dialog = shares.groupby(['scenario', 'seed', 'method', 'qtype', 'arm']).share.mean().reset_index()
    summary = dialog.groupby(['scenario', 'method', 'qtype', 'arm']).share.agg(['mean', 'size']).reset_index().rename(columns={'mean': 'share', 'size': 'n'})
    totals = truth.groupby(['scenario', 'qtype']).size()
    summary['n_total'] = summary.scenario.map(truth.groupby('scenario').seed.nunique())
    summary['n_questions'] = [int(totals.loc[(s, q)]) for s, q in summary[['scenario', 'qtype']].itertuples(index=False, name=None)]
    return summary


def review(spec_path, archives_dir):
    spec_path, archives_dir = Path(spec_path).resolve(), Path(archives_dir).resolve()
    spec = read_json(spec_path)
    require(spec['schema'] == 'm5-archive-review-v1', 'Unknown review specification')
    outputs, checks = {}, {}
    with ExitStack() as stack:
        archives = {}
        for label, pin in spec['archives'].items():
            safe_member(pin['name'])
            archive = Archive(archives_dir/pin['name'], pin)
            stack.callback(archive.close)
            archives[label] = archive
        e1, supplement, qwen = (archives[k] for k in ('e1', 'supplement', 'qwen'))
        base = 'm4_e1_formal_20261203_v1/'
        manifest = e1.json(base + 'manifest.json')
        manifest_hash = e1.hashes[base + 'manifest.json']
        cfg = manifest['config']
        require(cfg['T'] == 300 and cfg['algorithm_seeds'] == [17, 37], 'Changed formal design')
        require(manifest['status'] == 'computed_pending_review' and manifest['mode'] == 'formal', 'Unexpected formal status')
        frozen = e1.json(base + 'config/frozen_config.json')
        require(frozen['plan_sha256'] == manifest['plan_sha256'], 'Frozen plan differs')
        require(qwen.hashes['full/frozen_e1_config.json'] == e1.hashes[base+'config/frozen_config.json'], 'Qwen frozen config differs')
        require(qwen.json('full/plan.json')['frozen_e1_plan_sha256'] == manifest['plan_sha256'], 'Qwen plan differs')
        require(qwen.hashes['full/notebook_snapshot.ipynb'] == manifest['code_sha256'] == e1.hashes[base+'config/notebook_snapshot.ipynb'], 'Execution notebook differs')
        package = supplement.json('package_manifest.json')
        require(package['formal_source_manifest_sha256'] == manifest_hash, 'Supplement package source differs')
        require(supplement.hashes['README.md'] == package['readme_sha256'], 'Supplement README differs')
        bound_runs = []
        for run in package['supplemental_runs']:
            prefix = 'supplemental/' + safe_member(run) + '/'
            nested = supplement.json(prefix + 'manifest.json')
            count = supplement.check_manifest(prefix + 'manifest.json')
            plan = supplement.json(prefix + 'config/analysis_plan.json')
            for obj in (nested, plan):
                require(obj['source_manifest_sha256'] == manifest_hash and obj['source_mode'] == 'formal'
                        and obj['config'] == cfg and obj['baselines'] == manifest['baselines']
                        and obj['creates_dialogues'] is False and obj['fixture'] is False,
                        'Supplement binding differs: ' + run)
            require(supplement.hashes[prefix + 'config/source_manifest.json'] == manifest_hash, 'Source manifest copy differs')
            if nested['experiment'] == 'E2':
                require(plan['source_outcomes_sha256'] == e1.hashes[base+'tables/evaluation_outcomes.csv']
                        and plan['source_replay_sha256'] == e1.hashes[base+'tables/replay.csv'], 'E2 raw input binding differs')
            bound_runs.append(dict(run=run, manifest_sha256=supplement.hashes[prefix+'manifest.json'], checked_files=count))
        checks['supplement_binding'] = bound_runs
        # Verify all compact source copies that map to these raw packages. Audit-only
        # historical files outside the three packages remain covered by their index.
        selection_path = (spec_path.parent/spec['result_selection']).resolve()
        selection = read_json(selection_path)
        compact_root = (selection_path.parent/selection['e1']['path']).resolve()
        require(sha(compact_root/'result_index.json') == selection['e1']['index_sha256'], 'Compact index changed')
        index = read_json(compact_root/'result_index.json')
        linked, external = [], []
        for name, info in index['files'].items():
            require(sha(compact_root/name) == info['sha256'], 'Compact source hash mismatch: ' + name)
            source = info['source']
            if source.startswith('outputs/formal/'):
                archive, member = e1, source.removeprefix('outputs/formal/')
            elif source.startswith('outputs/development/'):
                archive, member = supplement, 'supplemental/' + source.removeprefix('outputs/development/')
            else:
                external.append(name)
                continue
            expected = info.get('original_sha256', info['sha256'])
            require(archive.hashes[member] == expected, 'Compact/raw binding differs: ' + name)
            if info['relation'] == 'normalized_path':
                original, normalized = archive.json(member), read_json(compact_root/name)
                field = info['normalized_field']
                original.pop(field); normalized.pop(field)
                require(original == normalized, 'Normalization changed non-path data: ' + name)
            linked.append(name)
        checks['compact_raw_binding'] = dict(matched=len(linked), files=linked, index_only_files=external)
        episodes = [json.loads(line) for line in gzip.decompress(e1.raw(base+'data/evaluation_dialogues.jsonl.gz')).splitlines() if line]
        require(len(episodes) == 60, 'Formal dialogue count')
        for scene, offset in [('stable', 0), ('abrupt', 100)]:
            require(sorted(e['seed'] for e in episodes if e['scenario'] == scene) == list(range(930000+offset, 930030+offset)), 'Formal seed grid')
        truth = reconstruct_truth(episodes, cfg['T'])
        outcomes, replay = e1.csv(base+'tables/evaluation_outcomes.csv'), e1.csv(base+'tables/replay.csv')
        check_outcomes(outcomes, truth, cfg)
        selected_errors = check_selected(replay, outcomes, cfg)
        metrics = dialogue_means(replay)
        table_equal(metrics, e1.csv(base+'tables/episode_metrics.csv'), ['scenario', 'seed', 'method'], METRICS, 'E1 dialogue means')
        outputs['e1_question_truth.csv'], outputs['e1_dialogue_metrics.csv'] = truth, metrics
        checks['e1'] = dict(dialogues=len(episodes), questions=len(truth), four_arm_rows=len(outcomes),
                            replay_rows=len(replay), dialogue_metric_rows=len(metrics),
                            truth='all visible-prefix gold/evidence/old-values matched', selected_arm_max_abs_error=selected_errors,
                            outcome_scoring='archived four-arm scores joined; strategy outputs not regenerated')
        # E2 retains the same four-arm evaluations; only CTS selections change.
        e2 = 'supplemental/m4_e2_formal_source_20261203_v1/'
        variants, all_means, shares = {}, [], []
        for variant in ('default', 'constant_features'):
            rows = supplement.csv(e2 + f'tables/{variant}_cts_replay.csv')
            check_selected(rows, outcomes, cfg, methods=('LaplaceCTS',))
            if variant == 'default':
                table_equal(rows, replay[replay.method.eq('LaplaceCTS')], KEYS+['method', 'alg_seed'], ['arm']+METRICS, 'E2 default replay')
            variants[variant] = rows
            combined = pd.concat([replay[replay.method.ne('LaplaceCTS')], rows], ignore_index=True)
            all_means.append(dialogue_means(combined).assign(variant=variant))
            choice = query_shares(combined, truth)
            table_equal(choice, supplement.csv(e2+f'tables/{variant}_arm_choice_by_query_summary.csv'),
                        ['scenario', 'method', 'qtype', 'arm'], ['share', 'n', 'n_total', 'n_questions'], 'E2 query shares')
            shares.append(choice.assign(variant=variant))
        e2_means = pd.concat(all_means, ignore_index=True)
        table_equal(e2_means, supplement.csv(e2+'tables/episode_metrics.csv'), ['scenario', 'seed', 'method', 'variant'], METRICS, 'E2 dialogue means')
        outputs['e2_dialogue_metrics.csv'] = e2_means
        outputs['e2_query_shares.csv'] = pd.concat(shares, ignore_index=True)
        published_pairs = supplement.csv(e2+'tables/variant_dialogue_differences.csv')
        keys = ['scenario', 'seed', 'method']
        diffs = (all_means[0].set_index(keys)[METRICS] - all_means[1].set_index(keys)[METRICS]).reset_index().melt(keys, var_name='metric', value_name='difference')
        table_equal(diffs, published_pairs, keys+['metric'], ['difference'], 'E2 paired differences')
        checks['e2'] = dict(cts_replay_rows={v:len(f) for v,f in variants.items()},
                            unchanged_methods='six non-CTS methods reuse E1 replay by the published replay-only design',
                            dialogue_metric_rows=len(e2_means), query_share_rows=len(outputs['e2_query_shares.csv']),
                            paired_difference_rows=len(diffs), source_outcomes_sha256=e1.hashes[base+'tables/evaluation_outcomes.csv'])
        # Rebuild phase means and cumulative paired means from E1 raw selections.
        phased = replay.assign(phase=np.where(replay.t < 150, 'pre', 'post'))
        phase_means = dialogue_means(phased, extra=('phase',))
        e3 = 'supplemental/m4_e3_formal_source_20261203_v1/'
        table_equal(phase_means, supplement.csv(e3+'tables/phase_episode_metrics.csv'),
                    ['scenario', 'seed', 'method', 'phase'], METRICS, 'E3 phase means')
        per_question = replay.groupby(KEYS+['method']).utility.mean().unstack('method')
        curves = []
        for scene in ('stable', 'abrupt'):
            values = per_question.loc[scene]
            for comparison, reference in [('cts_vs_fixed', manifest['baselines'][scene]), ('cts_vs_ts', 'TS'), ('cts_vs_router', 'RuleRouter')]:
                delta = (values.LaplaceCTS-values[reference]).groupby(level='seed').cumsum()
                mean = delta.groupby(level='t').mean().rename('effect').reset_index()
                curves.append(mean.assign(scenario=scene, comparison=comparison, reference=reference))
        cumulative = pd.concat(curves, ignore_index=True)
        table_equal(cumulative, supplement.csv(e3+'tables/cumulative_effects.csv'), ['scenario', 'comparison', 'reference', 't'], ['effect'], 'E3 cumulative means')
        outputs['e3_phase_metrics.csv'], outputs['e3_cumulative_means.csv'] = phase_means, cumulative
        checks['e3'] = dict(phase_dialogue_rows=len(phase_means), cumulative_mean_rows=len(cumulative),
                            intervals='published intervals retained; this review rebuilds means, not E3 bootstrap intervals')
        # The requested Qwen scope is receipt and hashes, not response rescoring.
        checks['qwen'] = dict(manifest_files=qwen.bound_count, frozen_e1_binding='matched',
                              response_rescoring=False, raw_replay_recomputed=False, new_api_calls=0)
        record = dict(schema='m5-archive-review-result-v1', created_utc=datetime.now(timezone.utc).isoformat(),
                      status='technical_review_passed_human_confirmation_pending', owner='Fang Ruiyu',
                      performed_by='Codex-assisted executable checks', human_acceptance=False,
                      config_sha256=sha(spec_path), verifier_sha256=sha(__file__),
                      original_e1_manifest_sha256=manifest_hash,
                      source_indexes={'E1': selection['e1']['index_sha256'], 'Qwen': selection['qwen']['index_sha256']},
                      archives={k:a.receipt for k,a in archives.items()}, checks=checks,
                      environment=dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__),
                      limitations=['No archived code executed; no new experiments or API calls.',
                                   'Archived four-arm scores were linked, not regenerated from context-building algorithms.',
                                   'M3 formal statistical signoff and human/member acceptance are not supplied by this check.',
                                   'New balanced-task extension and historical development ZIP acceptance are outside this review.'])
    return record, outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', default=str(Path(__file__).resolve().parents[1]/'configs/m5_archive_review_20261206.json'))
    parser.add_argument('--archives-dir', required=True)
    parser.add_argument('--output-dir', required=True)
    args = parser.parse_args()
    output = Path(args.output_dir).resolve()
    require(not output.exists(), 'Output already exists; choose a new directory')
    archive_root = Path(args.archives_dir).resolve()
    require(not output.is_relative_to(archive_root), 'Output must be separate from input archives')
    record, tables = review(args.config, archive_root)
    output.mkdir(parents=True, exist_ok=False)
    for name, table in tables.items():
        table.to_csv(output/name, index=False, lineterminator='\n')
    record['output_sha256'] = {name:sha(output/name) for name in tables}
    (output/'verification.json').write_text(json.dumps(record, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps(dict(status=record['status'], archives=len(record['archives']),
                          e1=record['checks']['e1'], e2=record['checks']['e2'], e3=record['checks']['e3'],
                          output=str(output)), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

"""Small synthetic corruption cases; no original archive or API is required."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import pandas as pd

if __package__:
    from . import m5_archive_review as review
else:
    import m5_archive_review as review


def episode():
    texts = ['For project P1: the dataset is V1.', 'Focus is project P1.',
             'For project P1: the data source is V2.', 'Focus is project P2.',
             'For project P2: the metric is V3.', 'For project P1: the dataset is V4.']
    return dict(seed=1, scenario='stable', history=[dict(id=i, text=s) for i,s in enumerate(texts)],
                probes=[dict(t=0, question='What is its current data source?', end=3,
                             gold='V2', evidence=2, old_values=['V1'], qtype='recent', state='A'),
                        dict(t=1, question='What is P1 current dataset?', end=5,
                             gold='V2', evidence=2, old_values=['V1'], qtype='historical', state='A')])


def frames():
    truth = review.reconstruct_truth([episode()], 2)
    rows, replay = [], []
    for q in truth.to_dict('records'):
        for arm in review.ARMS:
            correct = int(arm == 'recent_short')
            row = {k:q[k] for k in review.KEYS + ['question', 'qtype', 'state']}
            rows.append(dict(row, arm=arm, y=correct, cost=10, utility=correct-.01,
                             coverage=correct, outdated=0))
    outcomes = pd.DataFrame(rows)
    for q in truth.to_dict('records'):
        for method in review.METHODS:
            arm = method if method in review.ARMS else 'recent_short'
            source = outcomes[outcomes.t.eq(q['t']) & outcomes.arm.eq(arm)].iloc[0]
            for alg in [17, 37]:
                row = {k:source[k] for k in review.KEYS + ['arm'] + review.METRICS}
                replay.append(dict(row, method=method, alg_seed=alg))
    return truth, outcomes, pd.DataFrame(replay), dict(T=2, algorithm_seeds=[17, 37], **{'lambda': .5, 'cost_reference': 500})


class RawReviewTests(unittest.TestCase):
    def test_visible_prefix_alias_and_explicit_target(self):
        truth = review.reconstruct_truth([episode()], 2)
        self.assertEqual(truth.gold.tolist(), ['V2', 'V2'])
        self.assertEqual(truth.evidence.tolist(), [2, 2])
        self.assertEqual(truth.project.tolist(), ['P1', 'P1'])
        self.assertNotIn('V4', truth.gold.tolist())

    def test_corrupted_truth_is_rejected(self):
        for field, value in [('gold', 'V4'), ('evidence', 0), ('old_values', []), ('end', 99)]:
            with self.subTest(field=field):
                item = episode(); item['probes'][0][field] = value
                with self.assertRaises(ValueError): review.reconstruct_truth([item], 2)

    def test_missing_or_duplicate_question_is_rejected(self):
        item = episode(); item['probes'][1]['t'] = 0
        with self.assertRaisesRegex(ValueError, 'time grid'): review.reconstruct_truth([item], 2)
        with self.assertRaisesRegex(ValueError, 'Duplicate question'): review.reconstruct_truth([episode(), episode()], 2)

    def test_complete_grid_and_selected_values(self):
        truth, outcomes, replay, cfg = frames()
        review.check_outcomes(outcomes, truth, cfg)
        self.assertEqual(set(review.check_selected(replay, outcomes, cfg).values()), {0})

    def test_missing_arm_is_rejected(self):
        truth, outcomes, _, cfg = frames()
        with self.assertRaisesRegex(ValueError, 'Four-arm grid'): review.check_outcomes(outcomes.iloc[1:], truth, cfg)

    def test_changed_question_or_utility_is_rejected(self):
        truth, outcomes, _, cfg = frames()
        for field, value in [('question', 'wrong question'), ('utility', 10)]:
            changed = outcomes.copy(); changed.loc[0, field] = value
            with self.assertRaises(ValueError): review.check_outcomes(changed, truth, cfg)

    def test_changed_selected_arm_or_metric_is_rejected(self):
        _, outcomes, replay, cfg = frames()
        for field, value in [('arm', 'resolved_tfidf'), ('y', 0), ('cost', 11)]:
            changed = replay.copy()
            chosen = changed.index[changed.method.eq('LaplaceCTS')][0]
            changed.loc[chosen, field] = value
            with self.assertRaisesRegex(ValueError, 'Selected result mismatch'):
                review.check_selected(changed, outcomes, cfg)

    def test_duplicate_and_missing_algorithm_seed_are_rejected(self):
        _, outcomes, replay, cfg = frames()
        with self.assertRaisesRegex(ValueError, 'Duplicate replay'):
            review.check_selected(pd.concat([replay, replay.iloc[:1]]), outcomes, cfg)
        with self.assertRaisesRegex(ValueError, 'Replay grid'):
            review.check_selected(replay[replay.alg_seed.eq(17)], outcomes, cfg)

    def test_dialogue_aggregation_weights_algorithm_seeds_equally(self):
        rows = []
        for alg, number, value in [(17, 1, .2), (37, 3, .8)]:
            for _ in range(number):
                rows.append(dict(scenario='stable', seed=1, method='TS', alg_seed=alg,
                                 **dict.fromkeys(review.METRICS, value)))
        self.assertAlmostEqual(review.dialogue_means(pd.DataFrame(rows)).y.iloc[0], .5)

    def test_unselected_arm_zero_is_distinct_from_missing_query_type(self):
        truth, _, replay, _ = frames()
        cts = replay[replay.method.eq('LaplaceCTS')]
        summary = review.query_shares(cts, truth)
        self.assertEqual(len(summary), 8)
        self.assertTrue(summary[summary.arm.eq('tfidf')].share.eq(0).all())
        self.assertTrue(summary.n_questions.eq(1).all())
        recent_only = review.query_shares(cts[cts.t.eq(0)], truth[truth.t.eq(0)])
        self.assertEqual(set(recent_only.qtype), {'recent'})

    def test_zip_checksum_manifest_and_crc(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'fixture.zip'
            payload = b'synthetic data'
            manifest = {'files': {'table.csv': hashlib.sha256(payload).hexdigest()}}
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('manifest.json', json.dumps(manifest))
                archive.writestr('table.csv', payload)
            pin = dict(sha256=review.sha(path), manifest='manifest.json', download_url='fixture')
            archive = review.Archive(path, pin)
            try:
                self.assertEqual(archive.bound_count, 1)
                self.assertEqual(archive.receipt['crc'], 'passed')
            finally:
                archive.close()
            with self.assertRaisesRegex(ValueError, 'ZIP checksum'):
                review.Archive(path, dict(pin, sha256='0'*64))
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('manifest.json', json.dumps(manifest))
                archive.writestr('table.csv', b'corrupted')
            with self.assertRaisesRegex(ValueError, 'Member hash'):
                review.Archive(path, dict(pin, sha256=review.sha(path)))

    def test_cross_platform_unsafe_members_are_rejected(self):
        for path in ['../escape', '/absolute', r'C:\escape', 'C:relative', r'folder\escape', 'a/../../b']:
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'Unsafe'):
                review.safe_member(path)

    def test_table_comparison_checks_identity_and_duplicate_keys(self):
        a = pd.DataFrame(dict(seed=[1, 2], y=[.2, .8]))
        review.table_equal(a, a.iloc[::-1], ['seed'], ['y'], 'fixture')
        with self.assertRaisesRegex(ValueError, 'keyed values'):
            review.table_equal(a, a.assign(seed=[3, 4]), ['seed'], ['y'], 'fixture')
        with self.assertRaisesRegex(ValueError, 'duplicate keys'):
            review.table_equal(a, a.assign(seed=1), ['seed'], ['y'], 'fixture')


if __name__ == '__main__':
    unittest.main()

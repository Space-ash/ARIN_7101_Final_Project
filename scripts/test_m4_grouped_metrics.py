"""Statistical-contract tests for grouped analysis, independent of project artifacts."""

import unittest

import numpy as np
import pandas as pd

from m4_grouped_metrics import bootstrap_scores, dialogue_arrays, harmonic_accuracy


class GroupedMetricTests(unittest.TestCase):
    def test_harmonic_uses_zero_limit_and_does_not_reward_failure(self):
        np.testing.assert_allclose(harmonic_accuracy([[1, 1, 1], [1, 0, 1], [0, 0, 0]]), [1, 0, 0])
        self.assertAlmostEqual(float(harmonic_accuracy([1, .5, .25])), 3 / 7)
        self.assertLess(float(harmonic_accuracy([1, .1, .1])), float(harmonic_accuracy([.4, .4, .4])))
        with self.assertRaises(ValueError):
            harmonic_accuracy([1, -.1])

    @staticmethod
    def sample_frame():
        rows = []
        # Unequal group sizes and algorithm-row counts verify hierarchical averaging.
        for seed in [1, 2]:
            for method in ["LaplaceCTS", "RuleRouter"]:
                for alg_seed in [17, 37]:
                    for group in ["short", "long_only", "beyond_long"]:
                        n = 1 if alg_seed == 17 else 3
                        for _ in range(n):
                            y = int(alg_seed == 17) if seed == 1 else 1
                            rows.append(dict(seed=seed, method=method, alg_seed=alg_seed,
                                             window_group=group, y=y, cost=10, utility=y - .1))
        return pd.DataFrame(rows)

    def test_hierarchical_mean_weights_algorithm_seeds_and_dialogues(self):
        seeds, groups, cube, overall = dialogue_arrays(self.sample_frame(), "window3", ["LaplaceCTS", "RuleRouter"])
        self.assertEqual(seeds, [1, 2])
        self.assertEqual(len(groups), 3)
        np.testing.assert_allclose(cube[0, :, :, 0], .5)
        np.testing.assert_allclose(cube[1, :, :, 0], 1)
        np.testing.assert_allclose(overall[..., 0].mean(axis=0), .75)

    def test_missing_dialogue_group_fails_instead_of_silently_reweighting(self):
        frame = self.sample_frame()
        frame = frame[~(frame.seed.eq(1) & frame.method.eq("LaplaceCTS") & frame.window_group.eq("long_only"))]
        with self.assertRaisesRegex(ValueError, "Missing group"):
            dialogue_arrays(frame, "window3", ["LaplaceCTS", "RuleRouter"])

    def test_bootstrap_keeps_methods_paired_and_reselects_weakest_group(self):
        # The weakest group changes with the sampled dialogue; identical methods must tie in every draw.
        one_method = np.array([[.1, .9, .5], [.9, .1, .5]])
        cube = np.stack([one_method, one_method], axis=1)
        overall = np.full((2, 2), .5)
        indices = np.array([[0, 0], [1, 1], [0, 1]])
        point, draws, groups = bootstrap_scores(cube, overall, indices)
        np.testing.assert_allclose(draws[:, 0] - draws[:, 1], 0)
        np.testing.assert_allclose(point[:, 2], .5)
        np.testing.assert_allclose(draws[:, :, 2], [[.1, .1], [.1, .1], [.5, .5]])
        np.testing.assert_allclose(draws[2, :, 1], .5)
        self.assertEqual(groups.shape, (3, 2, 3))

    def test_net_utility_retains_signed_cost_penalty_in_paired_bootstrap(self):
        cube = np.full((2, 2, 3), .5)
        accuracy = np.full((2, 2), .5)
        utility = np.array([[-.2, -.3], [.6, .5]])
        point, draws, _ = bootstrap_scores(cube, accuracy, np.array([[0, 0], [1, 1], [0, 1]]), utility)
        np.testing.assert_allclose(point[:, 3], [.2, .1])
        np.testing.assert_allclose(draws[:, 0, 3] - draws[:, 1, 3], .1)
        self.assertLess(draws[0, 0, 3], 0)  # Utility is never shifted or clipped to an accuracy.


if __name__ == "__main__":
    unittest.main()

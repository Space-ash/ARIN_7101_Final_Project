"""Structural and independent-truth checks using synthetic task fixtures only."""

from collections import Counter
from copy import deepcopy
from pathlib import Path
import unittest

from m4_balanced_task import CELLS, GROUPS, audit_balanced, generate_balanced
from m4_variants import load_namespace


NOTEBOOK = Path(__file__).resolve().parents[1] / "ARIN7101_Context_Bandit_Release_Notebook.ipynb"


class BalancedTaskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.namespace = load_namespace(NOTEBOOK)
        cls.cfg = dict(T=60, budgets={"recent_short": 128, "recent_long": 512,
                                    "tfidf": 256, "resolved_tfidf": 256})
        cls.plan = dict(turns=60, blocks=1, block_turns=60, projects=6)
        cls.episode = generate_balanced(11, cls.plan, cls.namespace, cls.cfg)

    def test_complete_equal_cells_and_reconstructed_truth(self):
        audit = audit_balanced(self.episode, self.plan, self.namespace, self.cfg)
        self.assertTrue(audit["passed"], audit["errors"])
        self.assertEqual(audit["question_count"], 60)
        self.assertEqual(audit["group_counts"], dict.fromkeys(GROUPS, 10))
        observed = Counter((p["window"], p["cue"], p["conflict"]) for p in self.episode["probes"])
        self.assertEqual(observed, dict.fromkeys(CELLS, 5))

    def test_generator_is_reproducible_without_answer_reader(self):
        namespace = dict(self.namespace)
        def forbidden(*args, **kwargs):
            raise AssertionError("Sample generation cannot consult answers or correctness")
        namespace["rule_reader"] = forbidden
        namespace["evaluate_episode"] = forbidden
        repeated = generate_balanced(11, self.plan, namespace, self.cfg)
        self.assertEqual(repeated, self.episode)

    def test_production_quotas_and_time_blocks(self):
        cfg = dict(self.cfg, T=300)
        plan = dict(self.plan, turns=300, blocks=5)
        episode = generate_balanced(19, plan, self.namespace, cfg)
        audit = audit_balanced(episode, plan, self.namespace, cfg)
        self.assertTrue(audit["passed"], audit["errors"])
        self.assertEqual(audit["group_counts"], dict.fromkeys(GROUPS, 50))
        self.assertEqual(len(audit["block_cells"]), 60)
        self.assertTrue(all(row["count"] == 5 for row in audit["block_cells"]))

    def test_corrupt_gold_evidence_window_conflict_and_quota_are_rejected(self):
        alterations = {"gold": "V0", "evidence": 0, "window": "invalid",
                       "conflict": "invalid", "block": 9, "age": -1,
                       "short_covered": 7, "state": "B"}
        for name, value in alterations.items():
            with self.subTest(field=name):
                episode = deepcopy(self.episode)
                episode["probes"][0][name] = value
                audit = audit_balanced(episode, self.plan, self.namespace, self.cfg)
                self.assertFalse(audit["passed"])
                self.assertTrue(audit["errors"])

    def test_corrupt_bank_assignment_is_rejected(self):
        episode = deepcopy(self.episode)
        first = episode["bank_assignment"][0]
        first["conflict"] = "updated" if first["conflict"] == "none" else "none"
        audit = audit_balanced(episode, self.plan, self.namespace, self.cfg)
        self.assertFalse(audit["passed"])

    def test_invalid_quota_and_changed_window_budget_are_rejected(self):
        with self.assertRaises(ValueError):
            generate_balanced(1, dict(self.plan, block_turns=59, turns=59), self.namespace, dict(self.cfg, T=59))
        with self.assertRaises(ValueError):
            generate_balanced(1, self.plan, self.namespace,
                              dict(self.cfg, budgets=dict(self.cfg["budgets"], recent_long=256)))


if __name__ == "__main__":
    unittest.main()

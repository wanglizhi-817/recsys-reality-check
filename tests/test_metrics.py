import unittest

from recsys_reality_check.metrics import (
    bootstrap_delta,
    evaluate_requests,
    ope_metrics,
    popularity_exposure,
    ranking_metrics,
    system_metrics,
)


class MetricsTest(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {"item_id": "a", "label": "1", "baseline_score": "0.1", "candidate_score": "0.9"},
            {"item_id": "b", "label": "0", "baseline_score": "0.9", "candidate_score": "0.2"},
            {"item_id": "c", "label": "0", "baseline_score": "0.8", "candidate_score": "0.1"},
        ]

    def test_candidate_ranking_is_better(self):
        baseline = ranking_metrics(self.rows, "baseline_score", 1)
        candidate = ranking_metrics(self.rows, "candidate_score", 1)
        self.assertEqual(baseline["recall"], 0.0)
        self.assertEqual(candidate["recall"], 1.0)
        self.assertGreater(candidate["ndcg"], baseline["ndcg"])

    def test_request_bootstrap_uses_paired_deltas(self):
        requests = {"r1": self.rows, "r2": self.rows}
        _, baseline = evaluate_requests(requests, "baseline_score", 1)
        _, candidate = evaluate_requests(requests, "candidate_score", 1)
        result = bootstrap_delta(baseline, candidate, "ndcg", rounds=100, seed=7)
        self.assertGreater(result["ci_low"], 0)
        self.assertEqual(result["p_improve"], 1.0)

    def test_user_cluster_bootstrap_is_reported(self):
        requests = {"r1": self.rows, "r2": self.rows}
        _, baseline = evaluate_requests(requests, "baseline_score", 1)
        _, candidate = evaluate_requests(requests, "candidate_score", 1)
        result = bootstrap_delta(
            baseline, candidate, "ndcg", rounds=50, seed=7, request_clusters={"r1": "u1", "r2": "u1"}
        )
        self.assertEqual(result["bootstrap_unit"], "user")
        self.assertEqual(result["cluster_count"], 1)

    def test_popularity_requires_explicit_signal(self):
        requests = {"r1": self.rows}
        self.assertIsNone(popularity_exposure(self.rows, requests, "candidate_score", 1))

    def test_system_metrics_are_request_weighted(self):
        rows = [
            {"request_id": "r1", "candidate_latency_ms": "10"},
            {"request_id": "r1", "candidate_latency_ms": "10"},
            {"request_id": "r1", "candidate_latency_ms": "10"},
            {"request_id": "r2", "candidate_latency_ms": "100"},
        ]
        result = system_metrics(rows)
        self.assertGreater(result["candidate_latency_p50_ms"], 40)

    def test_ope_requires_explicit_logged_action(self):
        rows = [{"request_id": "r1", "reward": "1", "logging_propensity": "0.5", "candidate_probability": "1"}]
        self.assertIsNone(ope_metrics(rows))
        rows[0]["logged_action"] = "1"
        result = ope_metrics(rows)
        self.assertIsNotNone(result)
        self.assertEqual(result["logged_decisions"], 1)

    def test_doubly_robust_uses_target_expectation_over_all_actions(self):
        rows = [
            {"request_id": "r1", "item_id": "a", "logged_action": "1", "reward": "1",
             "logging_propensity": "0.5", "candidate_probability": "0.75", "reward_model_prediction": "0.6"},
            {"request_id": "r1", "item_id": "b", "logged_action": "0", "reward": "",
             "logging_propensity": "", "candidate_probability": "0.25", "reward_model_prediction": "0.2"},
        ]
        result = ope_metrics(rows)
        self.assertIsNotNone(result)
        self.assertAlmostEqual(result["doubly_robust"], 1.1)
        self.assertAlmostEqual(result["ips"], 1.5)

    def test_ope_rejects_incomplete_target_policy_mass(self):
        rows = [{"request_id": "r1", "logged_action": "1", "reward": "1", "logging_propensity": "0.5", "candidate_probability": "0.5"}]
        self.assertIsNone(ope_metrics(rows))


if __name__ == "__main__":
    unittest.main()

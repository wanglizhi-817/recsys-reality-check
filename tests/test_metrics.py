import unittest

from recsys_reality_check.metrics import bootstrap_delta, evaluate_requests, ranking_metrics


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


if __name__ == "__main__":
    unittest.main()

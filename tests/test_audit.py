import csv
import json
import tempfile
import unittest
from pathlib import Path

from recsys_reality_check import AuditConfig, audit_file
from recsys_reality_check.demo import generate_demo


class AuditTest(unittest.TestCase):
    def test_demo_detects_hidden_regressions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = generate_demo(root / "demo.csv", requests=120, candidates=20)
            result = audit_file(source, root / "report", AuditConfig(bootstrap_rounds=100))
            self.assertEqual(result["decision"], "HOLD")
            failed = {gate["name"] for gate in result["gates"] if gate["status"] == "FAIL"}
            self.assertIn("Recall safety", failed)
            self.assertIn("Cold-item safety", failed)
            self.assertIn("Serving latency", failed)
            for name in ("report.html", "report.json", "decision_card.md"):
                self.assertGreater((root / "report" / name).stat().st_size, 100)
            payload = json.loads((root / "report" / "report.json").read_text())
            self.assertEqual(payload["summary"]["requests"], 120)

    def test_feature_time_leakage_blocks_data_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = generate_demo(root / "demo.csv", requests=10, candidates=5)
            with source.open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
                columns = list(rows[0])
            rows[0]["feature_time"] = "2030-01-01T00:00:00+00:00"
            with source.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=columns)
                writer.writeheader()
                writer.writerows(rows)
            result = audit_file(source, root / "report", AuditConfig(bootstrap_rounds=10))
            data_gate = next(gate for gate in result["gates"] if gate["name"] == "Data integrity")
            self.assertEqual(data_gate["status"], "FAIL")
            self.assertEqual(result["decision"], "BLOCKED")

    def test_unknown_config_key_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text('{"not_a_real_gate": 1}')
            with self.assertRaises(ValueError):
                AuditConfig.from_json(path)
        with self.assertRaises(ValueError):
            AuditConfig(bootstrap_rounds=0).validate()

    def test_empty_and_invalid_label_exports_are_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "empty.csv"
            source.write_text("request_id,user_id,item_id,event_time,label,baseline_score,candidate_score\n")
            result = audit_file(source, root / "empty-report", AuditConfig(bootstrap_rounds=10))
            self.assertEqual(result["decision"], "BLOCKED")
            source = generate_demo(root / "bad.csv", requests=4, candidates=3)
            with source.open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
                columns = list(rows[0])
            rows[0]["label"] = "NaN"
            with source.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=columns)
                writer.writeheader()
                writer.writerows(rows)
            result = audit_file(source, root / "bad-report", AuditConfig(bootstrap_rounds=10))
            self.assertEqual(result["decision"], "BLOCKED")
            self.assertIn("invalid_label", {issue["code"] for issue in result["issues"]})


if __name__ == "__main__":
    unittest.main()

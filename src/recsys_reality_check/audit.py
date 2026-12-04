from __future__ import annotations

import csv
import json
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Mapping, Sequence

from .checks import run_data_checks
from .gates import promotion_gates
from .metrics import (
    bootstrap_delta,
    cold_recall,
    evaluate_requests,
    history_slices,
    ope_metrics,
    popularity_exposure,
    system_metrics,
)
from .report import write_reports


@dataclass(frozen=True)
class AuditConfig:
    k: int = 10
    bootstrap_rounds: int = 500
    seed: int = 2026
    cold_item_hours: float = 24.0
    max_p99_latency_ms: float = 30.0
    max_ope_weight: float = 20.0
    bootstrap_unit: str = "user"
    min_ndcg_ci_low: float = 0.0
    max_recall_loss: float = 0.01
    max_coverage_loss: float = 0.02
    max_cold_recall_loss: float = 0.01
    min_ope_ess: float = 100.0

    @classmethod
    def from_json(cls, path: str | Path) -> "AuditConfig":
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("config must be a JSON object")
        allowed = set(cls.__dataclass_fields__)
        unknown = sorted(set(payload) - allowed)
        if unknown:
            raise ValueError(f"unknown config keys: {', '.join(unknown)}")
        return cls(**payload).validate()

    def validate(self) -> "AuditConfig":
        if self.bootstrap_unit not in {"request", "user"}:
            raise ValueError("bootstrap_unit must be 'request' or 'user'")
        if self.k <= 0 or self.bootstrap_rounds <= 0:
            raise ValueError("k and bootstrap_rounds must be positive")
        if self.cold_item_hours < 0 or self.max_p99_latency_ms <= 0 or self.max_ope_weight <= 0:
            raise ValueError("cold_item_hours must be non-negative and system/OPE limits must be positive")
        if any(value < 0 for value in (
            self.max_recall_loss, self.max_coverage_loss, self.max_cold_recall_loss, self.min_ope_ess,
        )):
            raise ValueError("loss tolerances and min_ope_ess must be non-negative")
        return self


def _read_csv(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    with path.open("r", encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
        return rows, list(reader.fieldnames or [])


def _request_groups(rows: Sequence[Mapping[str, object]]) -> dict[str, list[Mapping[str, object]]]:
    grouped: dict[str, list[Mapping[str, object]]] = defaultdict(list)
    for row in rows:
        grouped[str(row.get("request_id", ""))].append(row)
    return dict(grouped)


def audit_file(input_path: str | Path, output_dir: str | Path, config: AuditConfig | None = None) -> dict[str, object]:
    config = config or AuditConfig()
    source = Path(input_path)
    out = Path(output_dir)
    rows, columns = _read_csv(source)
    issues = run_data_checks(rows, columns)

    required = {"request_id", "user_id", "item_id", "event_time", "label", "baseline_score", "candidate_score"}
    if not required.issubset(columns):
        result: dict[str, object] = {
            "schema_version": "1.1",
            "decision": "BLOCKED",
            "input": str(source),
            "config": asdict(config),
            "summary": {"rows": len(rows), "requests": 0, "items": 0, "users": 0},
            "issues": issues,
            "gates": [],
            "assumptions": {
                "evaluation_mode": "logged_slate_replay",
                "causal_claim": False,
                "warning": "Required columns are missing; no model comparison was performed.",
            },
        }
        write_reports(result, out)
        return result

    requests = _request_groups(rows)
    request_users = {request_id: str(group[0].get("user_id", request_id)) for request_id, group in requests.items() if group}
    clusters = request_users if config.bootstrap_unit == "user" else None
    baseline, baseline_per_request = evaluate_requests(requests, "baseline_score", config.k)
    candidate, candidate_per_request = evaluate_requests(requests, "candidate_score", config.k)
    comparison = {}
    for metric in ("ndcg", "recall", "hit_rate", "mrr"):
        comparison[metric] = bootstrap_delta(
            baseline_per_request,
            candidate_per_request,
            metric,
            config.bootstrap_rounds,
            config.seed,
            request_clusters=clusters,
        )
        comparison[metric].update({"baseline": baseline[metric], "candidate": candidate[metric]})
    comparison["coverage"] = {
        "baseline": baseline["coverage"],
        "candidate": candidate["coverage"],
        "delta": candidate["coverage"] - baseline["coverage"],
        "ci_low": candidate["coverage"] - baseline["coverage"],
        "ci_high": candidate["coverage"] - baseline["coverage"],
        "p_improve": float(candidate["coverage"] > baseline["coverage"]),
    }

    baseline_cold = cold_recall(requests, "baseline_score", config.k, config.cold_item_hours)
    candidate_cold = cold_recall(requests, "candidate_score", config.k, config.cold_item_hours)
    cold_delta = None if baseline_cold is None or candidate_cold is None else candidate_cold - baseline_cold
    slices = {
        "baseline_history": history_slices(requests, "baseline_score", config.k),
        "candidate_history": history_slices(requests, "candidate_score", config.k),
        "cold_recall_baseline": baseline_cold,
        "cold_recall_candidate": candidate_cold,
        "cold_recall_delta": cold_delta,
        "head_exposure_baseline": popularity_exposure(rows, requests, "baseline_score", config.k),
        "head_exposure_candidate": popularity_exposure(rows, requests, "candidate_score", config.k),
    }
    system = system_metrics(rows)
    ope = ope_metrics(rows, config.max_ope_weight)
    thresholds = {
        "min_ndcg_ci_low": config.min_ndcg_ci_low,
        "max_recall_loss": config.max_recall_loss,
        "max_coverage_loss": config.max_coverage_loss,
        "max_cold_recall_loss": config.max_cold_recall_loss,
        "max_p99_latency_ms": config.max_p99_latency_ms,
        "min_ope_ess": config.min_ope_ess,
    }
    decision, gates = promotion_gates(issues, comparison, slices, system, ope, thresholds)

    result = {
        "schema_version": "1.1",
        "decision": decision,
        "input": str(source),
        "config": asdict(config),
        "summary": {
            "rows": len(rows),
            "requests": len(requests),
            "items": len({row.get("item_id") for row in rows}),
            "users": len({row.get("user_id") for row in rows}),
        },
        "issues": issues,
        "comparison": comparison,
        "slices": slices,
        "system": system,
        "ope": ope,
        "gates": gates,
        "assumptions": {
            "evaluation_mode": "logged_slate_replay",
            "judgment_scope": "only exported candidate rows with observed labels",
            "causal_claim": False,
            "bootstrap_unit": config.bootstrap_unit,
            "warning": "Metrics do not identify outcomes for unseen items; randomized online validation is still required.",
        },
    }
    out.mkdir(parents=True, exist_ok=True)
    write_reports(result, out)
    return result

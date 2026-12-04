from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import datetime
from typing import Mapping, Sequence


def parse_time(value: object) -> datetime | None:
    if value in (None, ""):
        return None
    text = str(value).replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def run_data_checks(rows: Sequence[Mapping[str, object]], columns: Sequence[str]) -> list[dict[str, object]]:
    issues: list[dict[str, object]] = []
    required = ("request_id", "user_id", "item_id", "event_time", "label", "baseline_score", "candidate_score")
    missing_columns = [column for column in required if column not in columns]
    if missing_columns:
        issues.append({"severity": "error", "code": "missing_columns", "count": len(missing_columns), "detail": ", ".join(missing_columns)})
        return issues
    if not rows:
        return [{"severity": "error", "code": "empty_export", "count": 1, "detail": "audit input has no candidate rows"}]

    missing = Counter()
    bad_time = 0
    bad_scores = Counter()
    duplicates = 0
    seen: set[tuple[str, str]] = set()
    leakage = 0
    negative_age = 0
    invalid_propensity = 0
    invalid_candidate_probability = 0
    invalid_label = 0
    empty_identifier = 0
    inconsistent_latency_requests: set[str] = set()
    logged_actions = Counter()
    for row in rows:
        for column in required:
            if row.get(column) in (None, ""):
                missing[column] += 1
        key = (str(row.get("request_id", "")), str(row.get("item_id", "")))
        empty_identifier += any(not str(row.get(column, "")).strip() for column in ("request_id", "user_id", "item_id"))
        if key in seen:
            duplicates += 1
        seen.add(key)
        event_time = parse_time(row.get("event_time"))
        if event_time is None:
            bad_time += 1
        feature_time = parse_time(row.get("feature_time"))
        if event_time and feature_time and feature_time > event_time:
            leakage += 1
        for column in ("baseline_score", "candidate_score"):
            try:
                if not math.isfinite(float(row.get(column, ""))):
                    bad_scores[column] += 1
            except (TypeError, ValueError):
                bad_scores[column] += 1
        try:
            label = float(row.get("label", ""))
            invalid_label += not (math.isfinite(label) and label >= 0)
        except (TypeError, ValueError):
            invalid_label += 1
        if row.get("item_age_hours") not in (None, ""):
            try:
                negative_age += float(row["item_age_hours"]) < 0
            except (TypeError, ValueError):
                pass
        if row.get("logging_propensity") not in (None, ""):
            try:
                value = float(row["logging_propensity"])
                invalid_propensity += not (0 < value <= 1)
            except (TypeError, ValueError):
                invalid_propensity += 1
        if row.get("candidate_probability") not in (None, ""):
            try:
                value = float(row["candidate_probability"])
                invalid_candidate_probability += not (0 <= value <= 1)
            except (TypeError, ValueError):
                invalid_candidate_probability += 1
        if str(row.get("logged_action", "")).strip().lower() in {"1", "true", "yes", "y"}:
            logged_actions[str(row.get("request_id", ""))] += 1

    def add(severity: str, code: str, count: int, detail: str) -> None:
        if count:
            issues.append({"severity": severity, "code": code, "count": int(count), "detail": detail})

    add("error", "missing_values", sum(missing.values()), str(dict(missing)))
    add("error", "invalid_event_time", bad_time, "event_time must be ISO-8601")
    add("error", "invalid_scores", sum(bad_scores.values()), str(dict(bad_scores)))
    add("error", "invalid_label", invalid_label, "label must be finite and non-negative")
    add("error", "empty_identifier", empty_identifier, "request_id, user_id and item_id must be non-empty")
    add("error", "duplicate_request_item", duplicates, "duplicate (request_id, item_id) rows distort ranking metrics")
    add("error", "feature_time_leakage", leakage, "feature_time is later than event_time")
    add("error", "negative_item_age", negative_age, "item_age_hours is negative")
    add("error", "invalid_propensity", invalid_propensity, "logging_propensity must be in (0, 1]")
    add("error", "invalid_candidate_probability", invalid_candidate_probability, "candidate_probability must be in [0, 1]")

    latency_by_request: dict[str, set[float]] = defaultdict(set)
    for row in rows:
        if row.get("candidate_latency_ms") not in (None, ""):
            try:
                latency_by_request[str(row.get("request_id", ""))].add(round(float(row["candidate_latency_ms"]), 6))
            except (TypeError, ValueError):
                pass
    inconsistent_latency_requests = {request_id for request_id, values in latency_by_request.items() if len(values) > 1}
    add("warning", "inconsistent_request_latency", len(inconsistent_latency_requests), "candidate_latency_ms varies across rows in the same request; audit uses the request maximum")

    if any(column in columns for column in ("reward", "logging_propensity", "candidate_probability")):
        required_ope = {"reward", "logging_propensity", "candidate_probability", "logged_action"}
        missing_ope = sorted(required_ope - set(columns))
        if missing_ope:
            issues.append({"severity": "error", "code": "ope_missing_columns", "count": len(missing_ope), "detail": ", ".join(missing_ope)})
        else:
            wrong = sum(count != 1 for count in logged_actions.values())
            missing = len({str(row.get("request_id", "")) for row in rows}) - len(logged_actions)
            add("error", "invalid_logged_action_count", wrong + missing, "OPE requires exactly one logged_action per request")
            grouped_ope: dict[str, list[Mapping[str, object]]] = defaultdict(list)
            for row in rows:
                grouped_ope[str(row.get("request_id", ""))].append(row)
            missing_probability = sum(
                any(row.get("candidate_probability") in (None, "") for row in group)
                for group in grouped_ope.values()
            )
            bad_probability_mass = 0
            missing_logged_observation = 0
            for group in grouped_ope.values():
                observed = [row for row in group if str(row.get("logged_action", "")).strip().lower() in {"1", "true", "yes", "y"}]
                if len(observed) == 1:
                    missing_logged_observation += any(observed[0].get(field) in (None, "") for field in ("reward", "logging_propensity"))
                if not any(row.get("candidate_probability") in (None, "") for row in group):
                    try:
                        mass = sum(float(row["candidate_probability"]) for row in group)
                        bad_probability_mass += not math.isfinite(mass) or abs(mass - 1.0) > 1e-6
                    except (TypeError, ValueError):
                        bad_probability_mass += 1
            add("error", "ope_missing_candidate_probability", missing_probability, "target-policy probability is required for every candidate")
            add("error", "ope_invalid_probability_mass", bad_probability_mass, "candidate_probability must sum to 1 within each request")
            add("error", "ope_missing_logged_observation", missing_logged_observation, "logged action requires reward and logging_propensity")
            if "reward_model_prediction" in columns:
                incomplete_q = sum(row.get("reward_model_prediction") in (None, "") for row in rows)
                add("error", "ope_incomplete_reward_model", incomplete_q, "DR requires reward_model_prediction for every candidate action")

    suspicious = [column for column in columns if column.lower().startswith(("future_", "post_", "after_"))]
    if suspicious:
        issues.append({"severity": "warning", "code": "suspicious_feature_names", "count": len(suspicious), "detail": ", ".join(suspicious)})

    if "split" in columns:
        split_times: dict[str, list[datetime]] = defaultdict(list)
        for row in rows:
            parsed = parse_time(row.get("event_time"))
            if parsed:
                split_times[str(row.get("split", ""))].append(parsed)
        if split_times.get("train") and split_times.get("test") and max(split_times["train"]) >= min(split_times["test"]):
            issues.append({"severity": "warning", "code": "temporal_split_overlap", "count": 1, "detail": "train and test time windows overlap"})
    return issues

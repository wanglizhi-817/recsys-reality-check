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

    missing = Counter()
    bad_time = 0
    bad_scores = Counter()
    duplicates = 0
    seen: set[tuple[str, str]] = set()
    leakage = 0
    negative_age = 0
    invalid_propensity = 0
    for row in rows:
        for column in required:
            if row.get(column) in (None, ""):
                missing[column] += 1
        key = (str(row.get("request_id", "")), str(row.get("item_id", "")))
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

    def add(severity: str, code: str, count: int, detail: str) -> None:
        if count:
            issues.append({"severity": severity, "code": code, "count": int(count), "detail": detail})

    add("error", "missing_values", sum(missing.values()), str(dict(missing)))
    add("error", "invalid_event_time", bad_time, "event_time must be ISO-8601")
    add("error", "invalid_scores", sum(bad_scores.values()), str(dict(bad_scores)))
    add("error", "duplicate_request_item", duplicates, "duplicate (request_id, item_id) rows distort ranking metrics")
    add("error", "feature_time_leakage", leakage, "feature_time is later than event_time")
    add("error", "negative_item_age", negative_age, "item_age_hours is negative")
    add("error", "invalid_propensity", invalid_propensity, "logging_propensity must be in (0, 1]")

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

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from statistics import mean
from typing import Iterable, Mapping, Sequence


def _finite(value: object, default: float = 0.0) -> float:
    try:
        result = float(value)
        return result if math.isfinite(result) else default
    except (TypeError, ValueError):
        return default


def percentile(values: Sequence[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    pos = (len(ordered) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return ordered[lo]
    return ordered[lo] * (hi - pos) + ordered[hi] * (pos - lo)


def ranking_metrics(rows: Sequence[Mapping[str, object]], score_column: str, k: int) -> dict[str, float]:
    ranked = sorted(rows, key=lambda row: _finite(row.get(score_column)), reverse=True)
    labels = [_finite(row.get("label")) for row in ranked]
    positives = sum(1 for value in labels if value > 0)
    top = labels[:k]

    dcg = sum((2.0**value - 1.0) / math.log2(index + 2.0) for index, value in enumerate(top))
    ideal = sorted(labels, reverse=True)[:k]
    idcg = sum((2.0**value - 1.0) / math.log2(index + 2.0) for index, value in enumerate(ideal))
    ndcg = dcg / idcg if idcg else 0.0
    recall = sum(1 for value in top if value > 0) / positives if positives else 0.0
    hit = 1.0 if any(value > 0 for value in top) else 0.0
    reciprocal_rank = next((1.0 / (index + 1) for index, value in enumerate(labels) if value > 0), 0.0)
    return {"ndcg": ndcg, "recall": recall, "hit_rate": hit, "mrr": reciprocal_rank}


def evaluate_requests(
    requests: Mapping[str, Sequence[Mapping[str, object]]], score_column: str, k: int
) -> tuple[dict[str, float], dict[str, dict[str, float]]]:
    per_request = {request_id: ranking_metrics(rows, score_column, k) for request_id, rows in requests.items()}
    keys = ("ndcg", "recall", "hit_rate", "mrr")
    aggregate = {
        key: mean(values[key] for values in per_request.values()) if per_request else 0.0 for key in keys
    }

    top_items: list[str] = []
    all_items: set[str] = set()
    for rows in requests.values():
        all_items.update(str(row.get("item_id", "")) for row in rows)
        ranked = sorted(rows, key=lambda row: _finite(row.get(score_column)), reverse=True)[:k]
        top_items.extend(str(row.get("item_id", "")) for row in ranked)
    aggregate["coverage"] = len(set(top_items)) / max(1, len(all_items))
    return aggregate, per_request


def cold_recall(
    requests: Mapping[str, Sequence[Mapping[str, object]]], score_column: str, k: int, cold_hours: float
) -> float | None:
    recalls: list[float] = []
    for rows in requests.values():
        cold_positives = {
            str(row.get("item_id"))
            for row in rows
            if _finite(row.get("label")) > 0 and _finite(row.get("item_age_hours"), 1e12) <= cold_hours
        }
        if not cold_positives:
            continue
        ranked = sorted(rows, key=lambda row: _finite(row.get(score_column)), reverse=True)[:k]
        selected = {str(row.get("item_id")) for row in ranked}
        recalls.append(len(cold_positives & selected) / len(cold_positives))
    return mean(recalls) if recalls else None


def popularity_exposure(
    rows: Sequence[Mapping[str, object]], requests: Mapping[str, Sequence[Mapping[str, object]]], score_column: str, k: int
) -> float:
    counts = Counter(str(row.get("item_id", "")) for row in rows)
    if not counts:
        return 0.0
    head_count = max(1, math.ceil(len(counts) * 0.1))
    head = {item for item, _ in counts.most_common(head_count)}
    exposed: list[str] = []
    for group in requests.values():
        ranked = sorted(group, key=lambda row: _finite(row.get(score_column)), reverse=True)[:k]
        exposed.extend(str(row.get("item_id", "")) for row in ranked)
    return sum(1 for item in exposed if item in head) / max(1, len(exposed))


def history_slices(
    requests: Mapping[str, Sequence[Mapping[str, object]]], score_column: str, k: int
) -> dict[str, dict[str, float]]:
    buckets: dict[str, dict[str, Sequence[Mapping[str, object]]]] = defaultdict(dict)
    for request_id, rows in requests.items():
        history = _finite(rows[0].get("user_history_length")) if rows else 0.0
        label = "0-9" if history < 10 else "10-49" if history < 50 else "50-199" if history < 200 else "200+"
        buckets[label][request_id] = rows
    return {label: evaluate_requests(group, score_column, k)[0] for label, group in buckets.items()}


def bootstrap_delta(
    baseline: Mapping[str, Mapping[str, float]],
    candidate: Mapping[str, Mapping[str, float]],
    metric: str,
    rounds: int,
    seed: int,
) -> dict[str, float]:
    keys = sorted(set(baseline) & set(candidate))
    deltas = [candidate[key][metric] - baseline[key][metric] for key in keys]
    observed = mean(deltas) if deltas else 0.0
    if not deltas or rounds <= 0:
        return {"delta": observed, "ci_low": observed, "ci_high": observed, "p_improve": float(observed > 0)}
    rng = random.Random(seed)
    sampled = [mean(rng.choice(deltas) for _ in deltas) for _ in range(rounds)]
    return {
        "delta": observed,
        "ci_low": percentile(sampled, 0.025),
        "ci_high": percentile(sampled, 0.975),
        "p_improve": sum(value > 0 for value in sampled) / len(sampled),
    }


def system_metrics(rows: Sequence[Mapping[str, object]]) -> dict[str, float | None]:
    def values(column: str) -> list[float]:
        result = []
        for row in rows:
            raw = row.get(column)
            if raw not in (None, ""):
                result.append(_finite(raw))
        return result

    candidate_latency = values("candidate_latency_ms")
    baseline_latency = values("baseline_latency_ms")
    candidate_cost = values("candidate_cost_micros")
    return {
        "candidate_latency_p50_ms": percentile(candidate_latency, 0.5) if candidate_latency else None,
        "candidate_latency_p99_ms": percentile(candidate_latency, 0.99) if candidate_latency else None,
        "baseline_latency_p99_ms": percentile(baseline_latency, 0.99) if baseline_latency else None,
        "candidate_cost_mean_micros": mean(candidate_cost) if candidate_cost else None,
    }


def ope_metrics(rows: Sequence[Mapping[str, object]], max_weight: float = 20.0) -> dict[str, float] | None:
    required = ("reward", "logging_propensity", "candidate_probability")
    if not rows or not all(all(row.get(column) not in (None, "") for column in required) for row in rows):
        return None
    weights: list[float] = []
    rewards: list[float] = []
    direct: list[float] = []
    corrections: list[float] = []
    has_reward_model = all(row.get("reward_model_prediction") not in (None, "") for row in rows)
    for row in rows:
        propensity = max(_finite(row.get("logging_propensity")), 1e-9)
        weight = min(max_weight, _finite(row.get("candidate_probability")) / propensity)
        reward = _finite(row.get("reward"))
        weights.append(weight)
        rewards.append(reward)
        if has_reward_model:
            prediction = _finite(row.get("reward_model_prediction"))
            direct.append(prediction)
            corrections.append(weight * (reward - prediction))
    ips = mean(weight * reward for weight, reward in zip(weights, rewards))
    snips = sum(weight * reward for weight, reward in zip(weights, rewards)) / max(1e-9, sum(weights))
    ess = sum(weights) ** 2 / max(1e-9, sum(weight**2 for weight in weights))
    result = {"ips": ips, "snips": snips, "ess": ess, "max_weight": max(weights)}
    if has_reward_model:
        result["doubly_robust"] = mean(direct) + mean(corrections)
    return result

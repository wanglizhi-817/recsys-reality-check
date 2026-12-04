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
) -> float | None:
    """Return top-decile popularity exposure only when an explicit popularity signal exists.

    Candidate frequency is an availability signal, not item popularity. Using it as a
    popularity proxy can invert the interpretation when retrieval policies differ.
    """
    if not rows or any(row.get("item_popularity") in (None, "") for row in rows):
        return None
    item_popularity: dict[str, float] = {}
    for row in rows:
        item = str(row.get("item_id", ""))
        item_popularity[item] = max(item_popularity.get(item, float("-inf")), _finite(row.get("item_popularity")))
    head_count = max(1, math.ceil(len(item_popularity) * 0.1))
    head = {item for item, _ in sorted(item_popularity.items(), key=lambda pair: pair[1], reverse=True)[:head_count]}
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
    request_clusters: Mapping[str, str] | None = None,
) -> dict[str, float]:
    keys = sorted(set(baseline) & set(candidate))
    deltas = [candidate[key][metric] - baseline[key][metric] for key in keys]
    observed = mean(deltas) if deltas else 0.0
    if not deltas or rounds <= 0:
        return {
            "delta": observed,
            "ci_low": observed,
            "ci_high": observed,
            "p_improve": float(observed > 0),
            "bootstrap_unit": "user" if request_clusters else "request",
            "cluster_count": len(set(request_clusters.values())) if request_clusters else len(deltas),
        }
    rng = random.Random(seed)
    if request_clusters:
        cluster_values: dict[str, list[float]] = defaultdict(list)
        for request_id, delta in zip(keys, deltas):
            cluster_values[str(request_clusters.get(request_id, request_id))].append(delta)
        clusters = sorted(cluster_values)
        sampled = []
        for _ in range(rounds):
            draw = [rng.choice(clusters) for _ in clusters]
            values = [value for cluster in draw for value in cluster_values[cluster]]
            sampled.append(mean(values))
        bootstrap_unit = "user"
        cluster_count = len(clusters)
    else:
        sampled = [mean(rng.choice(deltas) for _ in deltas) for _ in range(rounds)]
        bootstrap_unit = "request"
        cluster_count = len(deltas)
    return {
        "delta": observed,
        "ci_low": percentile(sampled, 0.025),
        "ci_high": percentile(sampled, 0.975),
        "p_improve": sum(value > 0 for value in sampled) / len(sampled),
        "bootstrap_unit": bootstrap_unit,
        "cluster_count": cluster_count,
    }


def system_metrics(rows: Sequence[Mapping[str, object]]) -> dict[str, float | None]:
    """Aggregate system metrics at request level, not candidate-row level."""
    grouped: dict[str, list[Mapping[str, object]]] = defaultdict(list)
    for row in rows:
        grouped[str(row.get("request_id", ""))].append(row)

    def values(column: str) -> list[float]:
        result = []
        for group in grouped.values():
            observed = [_finite(row.get(column)) for row in group if row.get(column) not in (None, "")]
            if observed:
                result.append(max(observed))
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


def _truthy(value: object) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def ope_metrics(rows: Sequence[Mapping[str, object]], max_weight: float = 20.0) -> dict[str, float] | None:
    """Estimate policy value from one explicitly marked logged action per decision.

    Candidate-set rows are not independent logged decisions. OPE is therefore disabled
    unless `logged_action` identifies the action whose reward and propensity were observed.
    """
    required = ("reward", "logging_propensity", "candidate_probability", "logged_action")
    if not rows or not all(column in rows[0] for column in required):
        return None
    grouped: dict[str, list[Mapping[str, object]]] = defaultdict(list)
    for row in rows:
        grouped[str(row.get("request_id", ""))].append(row)
    if not grouped or any(sum(_truthy(row.get("logged_action")) for row in group) != 1 for group in grouped.values()):
        return None
    weights: list[float] = []
    rewards: list[float] = []
    direct_expectations: list[float] = []
    corrections: list[float] = []
    has_reward_model = all(row.get("reward_model_prediction") not in (None, "") for row in rows)
    for group in grouped.values():
        if any(row.get("candidate_probability") in (None, "") for row in group):
            return None
        probability_mass = sum(_finite(row.get("candidate_probability")) for row in group)
        if abs(probability_mass - 1.0) > 1e-6:
            return None
        logged = next(row for row in group if _truthy(row.get("logged_action")))
        if logged.get("reward") in (None, "") or logged.get("logging_propensity") in (None, ""):
            return None
        propensity = max(_finite(logged.get("logging_propensity")), 1e-9)
        weight = min(max_weight, _finite(logged.get("candidate_probability")) / propensity)
        reward = _finite(logged.get("reward"))
        weights.append(weight)
        rewards.append(reward)
        if has_reward_model:
            direct_expectations.append(sum(
                _finite(row.get("candidate_probability")) * _finite(row.get("reward_model_prediction"))
                for row in group
            ))
            logged_prediction = _finite(logged.get("reward_model_prediction"))
            corrections.append(weight * (reward - logged_prediction))
    ips = mean(weight * reward for weight, reward in zip(weights, rewards))
    snips = sum(weight * reward for weight, reward in zip(weights, rewards)) / max(1e-9, sum(weights))
    ess = sum(weights) ** 2 / max(1e-9, sum(weight**2 for weight in weights))
    result = {"ips": ips, "snips": snips, "ess": ess, "max_weight": max(weights), "logged_decisions": len(grouped)}
    if has_reward_model:
        result["doubly_robust"] = mean(
            direct + correction for direct, correction in zip(direct_expectations, corrections)
        )
    return result

from __future__ import annotations

import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path


DEMO_COLUMNS = [
    "request_id",
    "user_id",
    "item_id",
    "event_time",
    "feature_time",
    "label",
    "baseline_score",
    "candidate_score",
    "user_history_length",
    "item_age_hours",
    "item_popularity",
    "baseline_latency_ms",
    "candidate_latency_ms",
    "candidate_cost_micros",
]


def generate_demo(path: str | Path, requests: int = 400, candidates: int = 30, seed: int = 2026) -> Path:
    """Generate a deterministic dataset where aggregate gains hide cold-item and latency regressions."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with target.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=DEMO_COLUMNS)
        writer.writeheader()
        for request_index in range(requests):
            history = rng.choice([rng.randint(0, 9), rng.randint(10, 49), rng.randint(50, 199), rng.randint(200, 1200)])
            positive_index = rng.randrange(candidates)
            cold_request = request_index % 4 == 0
            event_time = start + timedelta(minutes=request_index)
            baseline_latency = max(2.0, rng.gauss(10.5, 2.2))
            candidate_latency = max(5.0, rng.gauss(32.0, 7.5))
            candidate_cost = max(1.0, rng.gauss(19.0, 3.0))
            for item_index in range(candidates):
                label = 1 if item_index == positive_index else 0
                age = rng.uniform(0.2, 20.0) if cold_request and label else rng.uniform(36.0, 24.0 * 365)
                signal = 0.68 if label else 0.26
                baseline = signal + rng.gauss(0, 0.24)
                candidate = signal + rng.gauss(0, 0.14)
                if history >= 200 and label:
                    candidate += 0.11
                if cold_request and label:
                    candidate -= 0.48
                numeric_item_id = (request_index * 17 + item_index * 13) % 2500
                writer.writerow(
                    {
                        "request_id": f"req-{request_index:05d}",
                        "user_id": f"user-{request_index % 137:04d}",
                        "item_id": f"item-{numeric_item_id:05d}",
                        "event_time": event_time.isoformat(),
                        "feature_time": (event_time - timedelta(minutes=5)).isoformat(),
                        "label": label,
                        "baseline_score": f"{baseline:.8f}",
                        "candidate_score": f"{candidate:.8f}",
                        "user_history_length": history,
                        "item_age_hours": f"{age:.3f}",
                        "item_popularity": 1.0 / (1.0 + numeric_item_id),
                        "baseline_latency_ms": f"{baseline_latency:.3f}",
                        "candidate_latency_ms": f"{candidate_latency:.3f}",
                        "candidate_cost_micros": f"{candidate_cost:.3f}",
                    }
                )
    return target

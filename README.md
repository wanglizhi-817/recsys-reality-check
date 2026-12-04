# RecSys Reality Check

English | [简体中文](README_zh-CN.md) | [Evaluation protocol](docs/industrial-protocol.md)

<img src="docs/assets/reality-check-hero.svg" alt="Recommender model release evidence flow" width="100%" />

A pre-release review tool for recommender models. It compares a production baseline and a candidate on the same logged requests, then emits `PASS`, `HOLD`, or `BLOCKED` with auditable evidence.

## Problem

An offline NDCG gain is not a release decision. A review also needs to establish data validity, statistical confidence, recall and cold-item safety, catalog coverage, and serving cost. Reality Check turns those requirements into versioned gates. It does not train models or replace randomized online experiments.

## When it is valid

- Baseline and candidate rerank the same candidate slates.
- Labels, requests, and outcome windows are matched.
- One row represents one candidate in one request.
- Warehouse-scale logs are sampled upstream by request or user with a recorded protocol.

If a candidate changes retrieval, logged-slate replay cannot identify outcomes for unseen items and must not be presented as online lift.

## Input

Required:

```csv
request_id,user_id,item_id,event_time,label,baseline_score,candidate_score
```

Recommended:

```csv
feature_time,user_history_length,item_age_hours,item_popularity,
baseline_latency_ms,candidate_latency_ms,candidate_cost_micros
```

IPS/SNIPS/DR require one explicit logged action, its reward and logging propensity, and a complete target-policy probability distribution that sums to one within every request. The DR direct term integrates reward-model predictions over all candidate actions.

## Release gates

| Gate | Decision rule |
|---|---|
| Data integrity | Empty exports, invalid labels/scores, duplicates, and future features are `BLOCKED` |
| Ranking | User-cluster bootstrap NDCG lower bound must clear the configured threshold |
| Recall and coverage | An NDCG gain cannot hide a material safety regression |
| Cold inventory | Cold-item recall must stay within tolerance |
| Serving | Request-level P99 latency must meet the release limit |
| OPE support | Counterfactual claims require sufficient ESS |

## Run on a production review export

```bash
python -m pip install -e .

recsys-check audit /secure/model_review.csv \
  --out-dir /secure/release_candidate \
  --config examples/strict-gates.json \
  --bootstrap 2000 --bootstrap-unit user --fail-on-hold
```

The command writes `report.html`, `report.json`, and `decision_card.md`. `BLOCKED` exits with code 2; `HOLD` exits with code 3 when `--fail-on-hold` is set.

## Production boundary

Passing offline gates still requires state parity, shadow traffic, a rollback-tested canary, and a powered randomized experiment. This project is a single-node review executor, not a warehouse engine. Coverage is currently descriptive, and offline logs do not automatically remove exposure or position bias. The checked-in demo is a regression fixture, not a business result.

Measure project value by avoided invalid experiments, earlier risk detection, and shorter incident diagnosis—not by the number of reported metrics.

```bash
make test
```

See [ROADMAP.md](ROADMAP.md). MIT licensed.

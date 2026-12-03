# Industrial evaluation protocol

This document defines the assumptions behind RecSys Reality Check. The tool does not turn arbitrary observational data into causal truth. It makes assumptions visible and blocks common invalid comparisons.

## Logging contract

One row is one candidate item considered in one recommendation request.

### Required

| Column | Type | Meaning |
|---|---|---|
| `request_id` | string | Stable identifier for one ranking decision |
| `user_id` | string | Hashed or otherwise privacy-safe user key |
| `item_id` | string | Stable item key |
| `event_time` | ISO-8601 | Time of the decision, not ingestion time |
| `label` | number | Outcome used by the audited objective |
| `baseline_score` | number | Score from the current production model |
| `candidate_score` | number | Score from the proposed model |

### Recommended

| Column | Purpose |
|---|---|
| `feature_time` | Detect point-in-time leakage; must not exceed `event_time` |
| `user_history_length` | Audit who benefits from sequence complexity |
| `item_age_hours` | Cold/fresh inventory evaluation |
| `baseline_latency_ms` | System comparison |
| `candidate_latency_ms` | P50/P99 promotion gate |
| `candidate_cost_micros` | Unit economics |
| `split` | Temporal train/validation/test audit |

### Optional policy-evaluation fields

| Column | Meaning |
|---|---|
| `reward` | Observed outcome for the logged action |
| `logging_propensity` | Probability of the logged action under the logging policy |
| `candidate_probability` | Probability assigned by the candidate policy to that action |
| `reward_model_prediction` | Cross-fitted reward-model prediction for DR estimation |

If propensities are learned rather than logged, record that fact in the model card. Unobserved confounding remains unidentifiable from the audit alone.

## Statistical unit

Rows within a request share context, exposure and outcome mechanisms. They are not independent. Confidence intervals therefore resample request-level metric deltas, not individual candidate rows.

For user-level randomized experiments or strongly repeated users, a future release will offer user-cluster bootstrap. Until then, use request bootstrap as a pre-A/B diagnostic and avoid interpreting it as a final causal interval.

## Default gates

| Gate | Default |
|---|---|
| Data integrity | zero errors |
| Overall ranking | NDCG delta 95% bootstrap lower bound > 0 |
| Catalog coverage | delta >= -0.02 |
| Cold-item recall | delta >= -0.01 |
| Candidate P99 latency | <= 30 ms |
| OPE support, when present | effective sample size >= 100 |

Defaults are examples, not universal business policy. Every team should version its thresholds with the release artifact.

## Promotion meanings

- `PASS`: all available gates pass. Proceed to a controlled randomized online test.
- `HOLD`: one or more business/system gates fail. Fix or explicitly waive with an accountable owner.
- `BLOCKED`: required data is missing or structurally invalid. Do not interpret model metrics.

## Required online follow-up

Offline promotion does not prove incremental product impact. The online plan should specify:

1. randomization unit and contamination risks;
2. primary metric and guardrails;
3. minimum detectable effect and duration;
4. novelty and seasonality windows;
5. rollback conditions and owner;
6. cost and latency accounting;
7. long-term follow-up when the objective can change user state.

## Review questions for P8/P9-level design

1. What decision is the model changing: candidate inclusion, order, or policy?
2. Is the exported candidate set the same one both models would see online?
3. Which users/items fund the aggregate gain?
4. Does the added sequence/content/generative complexity help enough traffic to pay for itself?
5. Are logging support and overlap sufficient for the counterfactual claim?
6. Can the exact model, feature and index versions be reconstructed?
7. What is the fallback if the candidate times out or emits no valid items?
8. Which failure would this audit still miss, and how will the online experiment catch it?

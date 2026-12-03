<div align="center">

**🌐 [English](README.md) · [简体中文](README_zh-CN.md)**

# RecSys Reality Check

### Stop shipping AUC. Ship evidence.

**A zero-dependency production-readiness audit for recommender-system changes.**

[![CI](https://github.com/wanglizhi-817/recsys-reality-check/actions/workflows/ci.yml/badge.svg)](https://github.com/wanglizhi-817/recsys-reality-check/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Zero dependencies](https://img.shields.io/badge/runtime_dependencies-0-0b927d)](pyproject.toml)

[Industrial protocol](docs/industrial-protocol.md) · [Architecture](docs/architecture.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md)

</div>

---

Your candidate ranker improves NDCG by 2.7%. Should you ship it?

Maybe it learned future information. Maybe the win only exists for users with 200+ interactions. Maybe fresh inventory loses 18% recall. Maybe P99 latency doubled. Maybe the confidence interval crosses zero. **A point estimate cannot answer a production question.**

RecSys Reality Check turns impression-level CSV logs into an auditable promotion artifact:

```text
candidate + baseline + request context
                 │
                 ▼
 ranking quality · uncertainty · cold start · history slices
 data leakage · popularity exposure · OPE support · latency/cost
                 │
                 ▼
       PASS / HOLD / BLOCKED + HTML + JSON + Markdown card
```

![Demo audit showing a HOLD decision](docs/assets/demo-report.png)

## Why this exists

Most open-source RecSys projects help you train another model. This project answers the question senior engineers face before every launch:

> **Is the observed offline win trustworthy, who pays for it, and can the system serve it?**

It is intentionally model-agnostic. Use RecBole, TorchRec, Merlin, XGBoost, an in-house ranker, a long-sequence Transformer, or a generative retriever. Export two score columns and run the same gate.

## 60-second demo

```bash
git clone https://github.com/wanglizhi-817/recsys-reality-check.git
cd recsys-reality-check
python -m venv .venv && source .venv/bin/activate
python -m pip install -e .

recsys-check demo --out artifacts/demo.csv
recsys-check audit artifacts/demo.csv --out-dir artifacts/report
open artifacts/report/report.html   # macOS; use xdg-open on Linux
```

Expected decision:

```text
Decision: HOLD
  PASS  Data integrity: 0 (threshold: 0 errors)
  PASS  Overall ranking: ... (threshold: 95% CI lower bound > 0)
  FAIL  Recall safety: ... (threshold: delta >= -0.01)
  FAIL  Cold-item safety: ... (threshold: delta >= -0.01)
  FAIL  Serving latency: ... (threshold: P99 <= 30 ms)
```

The demo is deliberately realistic: the candidate wins aggregate ranking metrics and on long-history users, while hurting fresh items and P99 latency. A normal offline leaderboard says “ship”; the reality check says “hold”.

## What it audits

| Layer | Checks | Why senior reviewers care |
|---|---|---|
| Evidence | User-cluster bootstrap CI and probability of improvement | Respects repeated requests from the same user |
| Ranking | NDCG, Recall, Hit Rate, MRR, catalog coverage | Compares the actual candidate against the baseline |
| Inventory | Cold-item recall and head-item exposure | Finds gains funded by starving new or tail supply |
| Users | NDCG by history length: `0-9`, `10-49`, `50-199`, `200+` | Shows whether long-sequence complexity helps the intended population |
| Data trust | Missing values, duplicates, invalid scores, temporal leakage, split overlap | Blocks invalid experiments before metric discussion |
| Policy | IPS, SNIPS, Doubly Robust, ESS, max importance weight on explicitly marked logged actions | Prevents candidate rows from being misread as independent decisions |
| System | Candidate P50/P99 latency and mean cost | Treats tail latency and unit economics as product metrics |
| Release | Configurable promotion gates | Produces a repeatable artifact for model review and CI |

## Input contract

One row is one candidate item in one request.

Required columns:

```csv
request_id,user_id,item_id,event_time,label,baseline_score,candidate_score
```

Recommended production columns:

```csv
feature_time,user_history_length,item_age_hours,item_popularity,
baseline_latency_ms,candidate_latency_ms,candidate_cost_micros
```

Optional off-policy evaluation columns:

```csv
logged_action,reward,logging_propensity,candidate_probability,reward_model_prediction
```

See [the complete schema and logging contract](docs/industrial-protocol.md#logging-contract).

## Use it in CI

```bash
recsys-check audit nightly/export.csv \
  --out-dir artifacts/release-candidate \
  --config examples/strict-gates.json \
  --bootstrap 2000 \
  --max-p99-latency-ms 25 \
  --fail-on-hold
```

Archive these three files with the model release:

- `report.html` — human review
- `report.json` — automation and dashboards
- `decision_card.md` — pull request / model card summary

`BLOCKED` returns exit code 2. `HOLD` returns 0 by default because a business gate may require a documented waiver; add `--fail-on-hold` to return exit code 3 in strict CI.

## Design principles

1. **Baseline-relative, not leaderboard-first.** Production decisions compare a candidate to the system it replaces.
2. **Cluster on the deployment unit.** The default bootstrap resamples users, preserving repeated requests and every candidate row within a request.
3. **Every aggregate win needs slices.** New users, cold items, and history-rich users can move in opposite directions.
4. **Abstention is a feature.** If overlap or data quality is insufficient, the correct answer is “the logs cannot tell us”.
5. **Offline is a gate, not a verdict.** Randomized online validation remains the gold standard.
6. **No cloud required.** Audits run locally with no runtime dependency and no data upload.

## What this project is not

- Not another model zoo.
- Not an “offline A/B test” that promises causal truth from arbitrary logs.
- Not a replacement for randomized experiments.
- Not a dashboard that hides assumptions behind a single green number.

The default mode is explicitly **logged-slate replay**. It evaluates reordered items inside the exported, judged slate. It cannot identify outcomes for unseen items and does not remove exposure or position bias. Use logged propensities/OPE when its assumptions hold, and use a randomized online test for the launch decision.

The v0.x runner loads a local CSV into memory and is intended for controlled release-review extracts, not billion-row warehouse scans. For very large traffic, build a representative request/user sample upstream and preserve the sampling contract. Warehouse and distributed adapters belong in v0.3; hiding this scale boundary would be less industrial, not more.

## Roadmap

The first release keeps the core small and inspectable. Planned modules include:

- train-serving skew via PSI and distribution fingerprints;
- slate diversity, author/category concentration, and fatigue diagnostics;
- semantic-ID health: codebook utilization, collisions, churn, and constrained-decoding validity;
- long-sequence value curves versus latency/cost;
- adapters for RecBole, TorchRec and common warehouse exports;
- signed waivers and GitHub PR annotations;
- a public corpus of anonymized “offline win, online loss” failure cases.

See [ROADMAP.md](ROADMAP.md) and open a design discussion before implementing a large module.

## Contributing

The highest-value contributions are real failure modes, not more metrics. If a model passed offline review and failed online, please contribute a sanitized fixture, a test, and the gate that would have caught it. Read [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. See [LICENSE](LICENSE).

If this saves your team from one bad A/B test, please star the repository and share the failure mode that should be caught next.

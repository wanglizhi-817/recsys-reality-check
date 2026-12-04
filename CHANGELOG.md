# Changelog

## 0.3.0 — 2026-12-04

- Correct slate doubly robust evaluation: integrate the reward model over every target-policy action
- Require complete per-request candidate probabilities summing to one
- Reject incomplete logged observations and partial reward-model predictions

## 0.2.2 — 2026-12-04

- Add a release-evidence flow visualization to both READMEs

## 0.2.1 — 2026-12-04

- Block empty exports, invalid/non-finite labels and empty identifiers
- Validate release-configuration ranges before audit execution
- Rewrite English and Chinese READMEs around evidence scope, release gates and measurable operational value

## 0.2.0 — 2026-12-03

Industrial-correctness hardening after a P7-level launch review.

### Added

- User-cluster bootstrap with explicit audit metadata.
- Recall safety promotion gate.
- Strict `logged_action` contract for OPE.
- Versioned JSON gate configuration and `--fail-on-hold`.
- Result schema version and explicit logged-slate evidence boundary.
- Full Chinese README with visible language switching.

### Fixed

- Data-integrity errors now produce `BLOCKED`, not a waivable `HOLD`.
- Latency and cost aggregate per request instead of candidate row.
- Head exposure requires explicit `item_popularity`; candidate frequency is no longer treated as popularity.
- `report.json` is written for blocked audits as well as successful comparisons.
- Embedded report JSON is valid and machine-readable.

## 0.1.0 — 2026-12-03

- Initial baseline-relative audit kernel.
- Ranking metrics, bootstrap intervals, cold/history slices, data checks, OPE diagnostics, system gates and release artifacts.

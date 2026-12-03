# Roadmap

The project grows by failure modes, not by metric count.

## v0.1 — Trustworthy baseline-relative audit

- [x] Request-level ranking metrics
- [x] Bootstrap uncertainty
- [x] Cold-item and history-length slices
- [x] Data-integrity and temporal-leakage checks
- [x] Optional OPE support diagnostics
- [x] Latency/cost gates
- [x] HTML, JSON and Markdown artifacts

## v0.2 — Industrial correctness hardening

- [x] User-cluster bootstrap
- [x] Recall safety gate and `BLOCKED` data errors
- [x] Request-level latency aggregation
- [x] Explicit popularity signal instead of candidate-frequency proxy
- [x] OPE restricted to marked logged actions
- [x] Versioned JSON gate configuration and strict CI mode
- [x] Explicit logged-slate evidence boundary

## v0.2 — Distribution and slate health

- [ ] Train-serving PSI and drift fingerprints
- [ ] Author/category concentration and intra-list diversity
- [ ] Repetition, fatigue and session-level metrics
- [x] Config file for custom gate thresholds
- [ ] Signed waivers and GitHub annotations

## v0.3 — Modern RecSys modules

- [ ] Semantic-ID utilization, collision and churn audit
- [ ] Constrained-decoding validity and fallback analysis
- [ ] Long-sequence value-versus-cost curves
- [ ] Multimodal fresh-item cohort protocol
- [ ] RecBole and TorchRec adapters

## v1.0 — Open industrial review standard

- [ ] Versioned audit specification
- [ ] Signed promotion artifacts
- [ ] Public failure-case corpus
- [ ] Plugin API for company-specific checks
- [ ] Reproducible benchmark and governance process

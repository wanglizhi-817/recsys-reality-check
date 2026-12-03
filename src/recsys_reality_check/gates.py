from __future__ import annotations

from typing import Mapping, Sequence


def _gate(name: str, passed: bool | None, observed: object, threshold: str, why: str) -> dict[str, object]:
    return {"name": name, "status": "NA" if passed is None else "PASS" if passed else "FAIL", "observed": observed, "threshold": threshold, "why": why}


def promotion_gates(
    issues: Sequence[Mapping[str, object]],
    comparison: Mapping[str, Mapping[str, float]],
    slices: Mapping[str, object],
    system: Mapping[str, object],
    ope: Mapping[str, float] | None,
    max_p99_latency_ms: float,
) -> tuple[str, list[dict[str, object]]]:
    errors = sum(int(issue.get("count", 0)) for issue in issues if issue.get("severity") == "error")
    ndcg = comparison["ndcg"]
    coverage = comparison["coverage"]
    cold = slices.get("cold_recall_delta")
    latency = system.get("candidate_latency_p99_ms")
    gates = [
        _gate("Data integrity", errors == 0, errors, "0 errors", "Bad logs make every downstream estimate untrustworthy."),
        _gate("Overall ranking", ndcg["ci_low"] > 0, round(ndcg["ci_low"], 6), "95% CI lower bound > 0", "Require evidence, not a point estimate."),
        _gate("Catalog coverage", coverage["delta"] >= -0.02, round(coverage["delta"], 6), "delta >= -0.02", "Large coverage loss often hides popularity collapse."),
        _gate("Cold-item safety", None if cold is None else float(cold) >= -0.01, cold, "delta >= -0.01", "Do not fund an overall win by starving fresh inventory."),
        _gate("Serving latency", None if latency is None else float(latency) <= max_p99_latency_ms, latency, f"P99 <= {max_p99_latency_ms:g} ms", "Tail latency is a product metric."),
    ]
    if ope is not None:
        gates.append(_gate("OPE support", ope["ess"] >= 100, round(ope["ess"], 2), "ESS >= 100", "Low effective sample size means the logs cannot support the policy question."))
    failed = [gate for gate in gates if gate["status"] == "FAIL"]
    decision = "PASS" if not failed else "HOLD"
    return decision, gates

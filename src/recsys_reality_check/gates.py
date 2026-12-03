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
    thresholds: Mapping[str, float],
) -> tuple[str, list[dict[str, object]]]:
    errors = sum(int(issue.get("count", 0)) for issue in issues if issue.get("severity") == "error")
    ndcg = comparison["ndcg"]
    recall = comparison["recall"]
    coverage = comparison["coverage"]
    cold = slices.get("cold_recall_delta")
    latency = system.get("candidate_latency_p99_ms")
    gates = [
        _gate("Data integrity", errors == 0, errors, "0 errors", "Bad logs make every downstream estimate untrustworthy."),
        _gate("Overall ranking", ndcg["ci_low"] > thresholds["min_ndcg_ci_low"], round(ndcg["ci_low"], 6), f"95% CI lower bound > {thresholds['min_ndcg_ci_low']:g}", "Require evidence, not a point estimate."),
        _gate("Recall safety", recall["delta"] >= -thresholds["max_recall_loss"], round(recall["delta"], 6), f"delta >= -{thresholds['max_recall_loss']:g}", "An NDCG win must not hide a material loss in relevant-item retrieval."),
        _gate("Catalog coverage", coverage["delta"] >= -thresholds["max_coverage_loss"], round(coverage["delta"], 6), f"delta >= -{thresholds['max_coverage_loss']:g}", "Large coverage loss often hides popularity collapse."),
        _gate("Cold-item safety", None if cold is None else float(cold) >= -thresholds["max_cold_recall_loss"], cold, f"delta >= -{thresholds['max_cold_recall_loss']:g}", "Do not fund an overall win by starving fresh inventory."),
        _gate("Serving latency", None if latency is None else float(latency) <= thresholds["max_p99_latency_ms"], latency, f"P99 <= {thresholds['max_p99_latency_ms']:g} ms", "Tail latency is a product metric."),
    ]
    if ope is not None:
        gates.append(_gate("OPE support", ope["ess"] >= thresholds["min_ope_ess"], round(ope["ess"], 2), f"ESS >= {thresholds['min_ope_ess']:g}", "Low effective sample size means the logs cannot support the policy question."))
    failed = [gate for gate in gates if gate["status"] == "FAIL"]
    decision = "BLOCKED" if errors else "PASS" if not failed else "HOLD"
    return decision, gates

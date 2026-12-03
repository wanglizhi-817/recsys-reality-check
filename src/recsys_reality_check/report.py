from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Mapping


def _fmt(value: object, digits: int = 4) -> str:
    if value is None:
        return "N/A"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def _metric_card(name: str, payload: Mapping[str, object]) -> str:
    baseline = _fmt(payload.get("baseline"))
    candidate = _fmt(payload.get("candidate"))
    delta = float(payload.get("delta", 0.0))
    tone = "up" if delta > 0 else "down" if delta < 0 else "flat"
    ci = f"[{_fmt(payload.get('ci_low'))}, {_fmt(payload.get('ci_high'))}]"
    return f"""
    <article class="metric-card">
      <div class="metric-name">{html.escape(name)}</div>
      <div class="metric-delta {tone}">{delta:+.4f}</div>
      <div class="metric-grid"><span>Baseline <b>{baseline}</b></span><span>Candidate <b>{candidate}</b></span></div>
      <div class="metric-ci">95% bootstrap CI {ci}</div>
    </article>"""


def _gate_row(gate: Mapping[str, object]) -> str:
    status = str(gate.get("status", "NA"))
    return f"""
    <tr><td><span class="status {status.lower()}">{status}</span></td>
    <td><b>{html.escape(str(gate.get('name', '')))}</b><div class="why">{html.escape(str(gate.get('why', '')))}</div></td>
    <td>{html.escape(_fmt(gate.get('observed')))}</td><td>{html.escape(str(gate.get('threshold', '')))}</td></tr>"""


def _issue_row(issue: Mapping[str, object]) -> str:
    return f"<tr><td>{html.escape(str(issue.get('severity', '')))}</td><td>{html.escape(str(issue.get('code', '')))}</td><td>{issue.get('count', 0)}</td><td>{html.escape(str(issue.get('detail', '')))}</td></tr>"


def _history_rows(result: Mapping[str, object]) -> str:
    slices = result.get("slices", {})
    baseline = slices.get("baseline_history", {}) if isinstance(slices, Mapping) else {}
    candidate = slices.get("candidate_history", {}) if isinstance(slices, Mapping) else {}
    labels = ["0-9", "10-49", "50-199", "200+"]
    rows = []
    for label in labels:
        if label not in baseline and label not in candidate:
            continue
        b = baseline.get(label, {}).get("ndcg", 0.0)
        c = candidate.get(label, {}).get("ndcg", 0.0)
        rows.append(f"<tr><td>{label}</td><td>{_fmt(b)}</td><td>{_fmt(c)}</td><td class={'positive' if c-b>=0 else 'negative'}>{c-b:+.4f}</td></tr>")
    return "".join(rows)


def build_html(result: Mapping[str, object]) -> str:
    decision = str(result.get("decision", "BLOCKED"))
    summary = result.get("summary", {})
    comparison = result.get("comparison", {})
    slices = result.get("slices", {})
    system = result.get("system", {})
    metrics = "".join(_metric_card(name.upper(), comparison[name]) for name in ("ndcg", "recall", "mrr", "coverage") if name in comparison)
    gates = "".join(_gate_row(gate) for gate in result.get("gates", []))
    issues = result.get("issues", [])
    issue_rows = "".join(_issue_row(issue) for issue in issues) or '<tr><td colspan="4">No data-quality issues detected.</td></tr>'
    cold_delta = slices.get("cold_recall_delta") if isinstance(slices, Mapping) else None
    latency = system.get("candidate_latency_p99_ms") if isinstance(system, Mapping) else None
    failed = [gate for gate in result.get("gates", []) if gate.get("status") == "FAIL"]
    failed_names = ", ".join(str(gate.get("name")) for gate in failed) or "None"
    assumptions = result.get("assumptions", {})
    bootstrap_unit = assumptions.get("bootstrap_unit", "request") if isinstance(assumptions, Mapping) else "request"
    scope_warning = assumptions.get("warning", "") if isinstance(assumptions, Mapping) else ""
    payload = json.dumps(result, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>RecSys Reality Check</title><style>
:root{{--ink:#102033;--muted:#65758b;--line:#dce5ec;--bg:#f4f8fb;--navy:#0b253f;--teal:#0b927d;--red:#c43d46;--amber:#bd7610;--blue:#e8f3fb}}
*{{box-sizing:border-box}} body{{margin:0;font-family:Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:var(--ink);background:var(--bg)}}
.top{{background:linear-gradient(120deg,#07192d,#103d55 60%,#087d73);color:white;padding:48px 24px 84px}} .wrap{{max-width:1120px;margin:auto}}
.eyebrow{{font-size:12px;letter-spacing:1.8px;font-weight:800;color:#76e1d3}} h1{{font-size:42px;line-height:1.05;margin:12px 0}} .subtitle{{color:#d5e7ec;max-width:780px;font-size:17px}}
.decision{{margin-top:-52px;display:grid;grid-template-columns:220px 1fr;gap:18px;align-items:stretch}} .panel{{background:white;border:1px solid var(--line);border-radius:16px;padding:22px;box-shadow:0 10px 35px #16334c14}}
.decision-card{{background:{'#fff5e4' if decision=='HOLD' else '#e9f8f4' if decision=='PASS' else '#fff0f0'};border-color:{'#efd5a6' if decision=='HOLD' else '#b9e4d8' if decision=='PASS' else '#efc1c1'}}}
.decision-label{{font-size:12px;color:var(--muted);font-weight:800;letter-spacing:1px}} .decision-value{{font-size:44px;font-weight:900;color:{'#ad6500' if decision=='HOLD' else '#08745f' if decision=='PASS' else '#b42d39'}}}
.stats{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}} .stat span{{display:block;color:var(--muted);font-size:12px}} .stat b{{font-size:25px}}
main{{padding:30px 24px 70px}} h2{{margin:34px 0 12px;font-size:23px}} .metrics{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}} .metric-card{{background:white;border:1px solid var(--line);border-radius:14px;padding:17px}}
.metric-name{{font-size:12px;font-weight:800;color:var(--muted)}} .metric-delta{{font-size:28px;font-weight:900;margin:5px 0}} .up,.positive{{color:var(--teal)}} .down,.negative{{color:var(--red)}} .flat{{color:var(--muted)}}
.metric-grid{{display:flex;justify-content:space-between;gap:8px;font-size:12px}} .metric-grid span{{color:var(--muted)}} .metric-grid b{{display:block;color:var(--ink)}} .metric-ci{{font-size:11px;color:var(--muted);margin-top:10px}}
.grid2{{display:grid;grid-template-columns:1fr 1fr;gap:16px}} table{{width:100%;border-collapse:collapse;font-size:13px}} th{{text-align:left;background:var(--navy);color:white;padding:11px}} td{{border-bottom:1px solid var(--line);padding:11px;vertical-align:top}} .why{{font-size:11px;color:var(--muted);margin-top:3px}}
.status{{font-size:10px;font-weight:900;padding:5px 8px;border-radius:99px}} .pass{{color:#08745f;background:#dcf5ed}} .fail{{color:#b42d39;background:#ffe3e5}} .na{{color:#67788a;background:#edf1f4}}
.callout{{border-left:4px solid var(--teal);padding:14px 16px;background:#eaf8f5;border-radius:0 9px 9px 0}} code{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace}} .footer{{color:var(--muted);font-size:12px;margin-top:38px}}
@media(max-width:800px){{.decision,.grid2{{grid-template-columns:1fr}}.metrics,.stats{{grid-template-columns:1fr 1fr}}h1{{font-size:34px}}}}
</style></head><body>
<header class="top"><div class="wrap"><div class="eyebrow">RECSYS REALITY CHECK</div><h1>Stop shipping AUC.<br>Ship evidence.</h1><div class="subtitle">A production-readiness audit for recommender-system changes: ranking quality, uncertainty, cold inventory, long-history slices, data leakage, policy support, latency and cost.</div></div></header>
<main class="wrap"><section class="decision"><div class="panel decision-card"><div class="decision-label">PROMOTION DECISION</div><div class="decision-value">{decision}</div><div>Failed gates: {html.escape(failed_names)}</div></div><div class="panel stats">
<div class="stat"><span>Rows</span><b>{summary.get('rows',0):,}</b></div><div class="stat"><span>Requests</span><b>{summary.get('requests',0):,}</b></div><div class="stat"><span>Users</span><b>{summary.get('users',0):,}</b></div><div class="stat"><span>Items</span><b>{summary.get('items',0):,}</b></div>
</div></section><h2>Candidate vs. baseline</h2><section class="metrics">{metrics}</section>
<div class="callout" style="margin-top:16px"><b>Evidence boundary:</b> logged-slate replay with <b>{html.escape(str(bootstrap_unit))}-cluster bootstrap</b>. {html.escape(str(scope_warning))}</div>
<h2>Promotion gates</h2><section class="panel"><table><thead><tr><th>Status</th><th>Gate</th><th>Observed</th><th>Threshold</th></tr></thead><tbody>{gates}</tbody></table></section>
<section class="grid2"><div><h2>Long-history slices</h2><div class="panel"><table><thead><tr><th>History</th><th>Baseline NDCG</th><th>Candidate NDCG</th><th>Delta</th></tr></thead><tbody>{_history_rows(result)}</tbody></table></div></div>
<div><h2>Production signals</h2><div class="panel"><table><tr><td>Cold-item recall delta</td><td><b>{_fmt(cold_delta)}</b></td></tr><tr><td>Candidate latency P99</td><td><b>{_fmt(latency,2)} ms</b></td></tr><tr><td>Candidate mean cost</td><td><b>{_fmt(system.get('candidate_cost_mean_micros') if isinstance(system,Mapping) else None,2)} μs-equivalent</b></td></tr><tr><td>Head exposure (candidate)</td><td><b>{_fmt(slices.get('head_exposure_candidate') if isinstance(slices,Mapping) else None)}</b></td></tr></table></div></div></section>
<h2>Data trust</h2><section class="panel"><table><thead><tr><th>Severity</th><th>Check</th><th>Count</th><th>Detail</th></tr></thead><tbody>{issue_rows}</tbody></table></section>
<h2>What to do next</h2><div class="callout"><b>{'Do not promote yet.' if decision!='PASS' else 'Candidate is ready for a controlled online test.'}</b> This report is a pre-A/B gate, not a substitute for randomized online validation. Fix failed gates, regenerate the artifact, and preserve both JSON and HTML with the model release.</div>
<div class="footer">Generated by RecSys Reality Check · deterministic config and machine-readable result embedded below.</div><script type="application/json" id="audit-payload">{payload}</script></main></body></html>"""


def write_reports(result: Mapping[str, object], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "report.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    html_path = output_dir / "report.html"
    html_path.write_text(build_html(result), encoding="utf-8")
    decision = result.get("decision", "BLOCKED")
    failed = [gate for gate in result.get("gates", []) if gate.get("status") == "FAIL"]
    lines = [f"# RecSys promotion card: {decision}", "", f"Input: `{result.get('input', '')}`", "", "## Gates", ""]
    for gate in result.get("gates", []):
        mark = "✅" if gate.get("status") == "PASS" else "❌" if gate.get("status") == "FAIL" else "➖"
        lines.append(f"- {mark} **{gate.get('name')}**: {gate.get('observed')} (threshold: {gate.get('threshold')})")
    if failed:
        lines.extend(["", "## Required actions", ""] + [f"- Fix or explicitly waive: {gate.get('name')}" for gate in failed])
    lines.extend(["", "> This artifact is a pre-A/B gate. Randomized online validation is still required.", ""])
    (output_dir / "decision_card.md").write_text("\n".join(lines), encoding="utf-8")

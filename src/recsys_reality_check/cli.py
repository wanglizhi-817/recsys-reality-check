from __future__ import annotations

import argparse
import json
from dataclasses import replace
from pathlib import Path

from .audit import AuditConfig, audit_file
from .demo import generate_demo


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="recsys-check", description="Production-readiness audits for recommender-system changes.")
    root.add_argument("--version", action="version", version="recsys-reality-check 0.3.0")
    commands = root.add_subparsers(dest="command", required=True)

    demo = commands.add_parser("demo", help="Generate a deterministic industrial-style demo log.")
    demo.add_argument("--out", default="artifacts/demo/demo.csv")
    demo.add_argument("--requests", type=int, default=400)
    demo.add_argument("--candidates", type=int, default=30)
    demo.add_argument("--seed", type=int, default=2026)

    audit = commands.add_parser("audit", help="Audit a candidate ranker against a baseline.")
    audit.add_argument("input")
    audit.add_argument("--out-dir", default="artifacts/audit")
    audit.add_argument("--config", help="Versioned JSON config; explicit CLI values override it.")
    audit.add_argument("-k", type=int)
    audit.add_argument("--bootstrap", type=int)
    audit.add_argument("--bootstrap-unit", choices=("request", "user"))
    audit.add_argument("--seed", type=int)
    audit.add_argument("--cold-hours", type=float)
    audit.add_argument("--max-p99-latency-ms", type=float)
    audit.add_argument("--fail-on-hold", action="store_true", help="Return exit code 3 when business or system gates fail.")
    audit.add_argument("--json", action="store_true", help="Print the complete result JSON.")
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.command == "demo":
        output = generate_demo(args.out, args.requests, args.candidates, args.seed)
        print(f"Generated demo log: {output}")
        print(f"Next: recsys-check audit {output} --out-dir artifacts/demo/report")
        return 0
    try:
        config = AuditConfig.from_json(args.config) if args.config else AuditConfig()
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Invalid config: {error}")
        return 2
    overrides = {
        "k": args.k,
        "bootstrap_rounds": args.bootstrap,
        "bootstrap_unit": args.bootstrap_unit,
        "seed": args.seed,
        "cold_item_hours": args.cold_hours,
        "max_p99_latency_ms": args.max_p99_latency_ms,
    }
    try:
        config = replace(config, **{key: value for key, value in overrides.items() if value is not None}).validate()
    except ValueError as error:
        print(f"Invalid config: {error}")
        return 2
    result = audit_file(args.input, args.out_dir, config)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"Decision: {result['decision']}")
        for gate in result.get("gates", []):
            print(f"  {gate['status']:>4}  {gate['name']}: {gate['observed']} (threshold: {gate['threshold']})")
        print(f"HTML: {Path(args.out_dir) / 'report.html'}")
        print(f"JSON: {Path(args.out_dir) / 'report.json'}")
    if result["decision"] == "BLOCKED":
        return 2
    if result["decision"] == "HOLD" and args.fail_on_hold:
        return 3
    return 0

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .audit import AuditConfig, audit_file
from .demo import generate_demo


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="recsys-check", description="Production-readiness audits for recommender-system changes.")
    root.add_argument("--version", action="version", version="recsys-reality-check 0.1.0")
    commands = root.add_subparsers(dest="command", required=True)

    demo = commands.add_parser("demo", help="Generate a deterministic industrial-style demo log.")
    demo.add_argument("--out", default="artifacts/demo/demo.csv")
    demo.add_argument("--requests", type=int, default=400)
    demo.add_argument("--candidates", type=int, default=30)
    demo.add_argument("--seed", type=int, default=2026)

    audit = commands.add_parser("audit", help="Audit a candidate ranker against a baseline.")
    audit.add_argument("input")
    audit.add_argument("--out-dir", default="artifacts/audit")
    audit.add_argument("-k", type=int, default=10)
    audit.add_argument("--bootstrap", type=int, default=500)
    audit.add_argument("--seed", type=int, default=2026)
    audit.add_argument("--cold-hours", type=float, default=24.0)
    audit.add_argument("--max-p99-latency-ms", type=float, default=30.0)
    audit.add_argument("--json", action="store_true", help="Print the complete result JSON.")
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.command == "demo":
        output = generate_demo(args.out, args.requests, args.candidates, args.seed)
        print(f"Generated demo log: {output}")
        print(f"Next: recsys-check audit {output} --out-dir artifacts/demo/report")
        return 0
    config = AuditConfig(
        k=args.k,
        bootstrap_rounds=args.bootstrap,
        seed=args.seed,
        cold_item_hours=args.cold_hours,
        max_p99_latency_ms=args.max_p99_latency_ms,
    )
    result = audit_file(args.input, args.out_dir, config)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"Decision: {result['decision']}")
        for gate in result.get("gates", []):
            print(f"  {gate['status']:>4}  {gate['name']}: {gate['observed']} (threshold: {gate['threshold']})")
        print(f"HTML: {Path(args.out_dir) / 'report.html'}")
        print(f"JSON: {Path(args.out_dir) / 'report.json'}")
    return 2 if result["decision"] == "BLOCKED" else 0

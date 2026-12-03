# Contributing

Thank you for helping turn hard-won RecSys incidents into reusable engineering evidence.

## Contribution priority

1. Sanitized failure cases where offline review missed an online regression.
2. A regression fixture and a check/gate that would have caught the issue.
3. Corrections to assumptions, estimators or metric semantics.
4. Integrations that preserve the small, local-first audit kernel.

New metrics without a production decision they improve are unlikely to be accepted.

## Development

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
make test
make audit
```

The runtime package must remain dependency-free unless a proposal demonstrates that a dependency is essential and safe for enterprise use. Optional adapters may introduce extras later.

## Pull requests

- Add or update a deterministic test.
- State the failure mode and the false decision it prevents.
- Document statistical assumptions.
- Preserve backward compatibility of `report.json`, or clearly mark a schema change.
- Do not submit proprietary logs, identifiers or screenshots.

For large changes, open an issue with the design and a minimal fixture first.

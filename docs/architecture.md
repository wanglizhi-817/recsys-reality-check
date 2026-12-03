# Architecture

RecSys Reality Check is deliberately a small audit kernel with stable artifacts.

```mermaid
flowchart LR
  A[Impression-level CSV] --> B[Schema and trust checks]
  A --> C[Request grouping]
  C --> D[Baseline metrics]
  C --> E[Candidate metrics]
  D --> F[User-cluster bootstrap]
  E --> F
  C --> G[Cold/history/popularity slices]
  A --> H[OPE support diagnostics]
  A --> I[Latency and cost]
  B --> J[Promotion gates]
  F --> J
  G --> J
  H --> J
  I --> J
  J --> K[HTML report]
  J --> L[JSON artifact]
  J --> M[Markdown decision card]
```

## Package boundaries

- `checks.py`: assertions about whether the log is fit for evaluation.
- `metrics.py`: pure functions for ranking, cluster-aware uncertainty, slices, request-level system metrics and strict optional OPE.
- `gates.py`: explicit production policy; it does not compute metrics.
- `audit.py`: orchestration and stable result schema.
- `report.py`: human and machine-readable release artifacts.
- `demo.py`: deterministic failure case used by docs and smoke tests.

The separation is intentional: a company can replace promotion policy without changing metric computation, or add proprietary checks without sending data to an external service.

## Extension direction

The v0.2 plugin boundary will accept a result dictionary and return one or more checks and gates. Until the schema stabilizes, contributors should add a pure function plus a regression fixture rather than introducing a framework dependency.

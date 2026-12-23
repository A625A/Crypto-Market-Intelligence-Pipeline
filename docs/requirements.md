# V0.1 acceptance record

Sources are the prototype brief (P) and Andy DS Playbook V2.0 (A), section
numbers below. All six are required. See [progress](PROGRESS.md) for commands
and observed results. Tests are in tests/ and live evidence stays local.

| ID | Source | Observable criterion | Evidence / status |
|---|---|---|---|
| REQ-001 | P5–6,10 | Refresh three complete assets or preserve the previous publication | test_market_snapshot.py, real M1–M3 replay passed |
| REQ-002 | P7 | Preserve last predictors, exact labels, training-only transforms, identical test dates and benchmarks | test_forecasting.py, test_modeling_dataset.py, [results](evaluation/results.md) passed |
| REQ-003 | P8 | Issue before target, retain first batch and separate outcomes, score only closed targets | test_ledger.py passed, three real pending, first live evaluation outstanding |
| REQ-004 | P9,12 | Three working local views with both clocks, actions, filters, chart and honest empty states | test_dashboard.py and local Playwright walkthrough passed |
| REQ-005 | P4,11 | Check prior gaps, preserve news cutoff, investigate operating options without enabling jobs | [source review](data-feasibility.md), existing tests passed |
| REQ-006 | P1–3,13–16, A1–8 | Resume inside Codex with project guidance, local tickets, verified milestone and private study notes | AGENTS.md, WORKFLOW, PROGRESS, PROMPTS and local ignore checks reviewed |

Excluded from this release are remote publication, scheduled collection, trading,
additional predictive sources and claims of a durable statistical edge.

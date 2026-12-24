# Market-only experiment 0.1.0 · 2026-12-23 UTC

[Protocol](protocol.md) registered before fitting. Snapshot
`e81b52aa0d83424a9754afb093baff9d` from Binance spot. Gold SHA-256
`2b5f98ae865b4ef34e2701f29efa50c7b31c6627599e89ca7be62893eee841f5`.
The local manifest lists the original response and Silver digests.
Python 3.13.5, scikit-learn 1.10.0. Deterministic fit without tuning.

## Historical simulation

Three expanding folds trained on 1,845, 1,935 and 2,025 rows. Each held out
90 rows. The 90 unique test feature dates span Sep 23–Dec 21, 2026.
All methods use the same 270 asset-days. MAE and RMSE use returns in percent.

| Method | Accuracy | Brier | Log loss | MAE | RMSE |
|---|---:|---:|---:|---:|---:|
| Logistic + Ridge | 55.56% | 0.24798 | 0.68907 | 2.084% | 3.144% |
| Training frequency | 53.70% | 0.24961 | 0.69237 | — | — |
| 50% probability | 53.70% | 0.25000 | 0.69315 | — | — |
| Zero return | — | — | — | 2.096% | 3.189% |

| Pair · 90 rows each | Accuracy | Brier | Model MAE | Zero MAE |
|---|---:|---:|---:|---:|
| BTCUSDT | 52.22% | 0.24882 | 1.941% | 1.932% |
| ETHUSDT | 56.67% | 0.24766 | 2.076% | 2.091% |
| SOLUSDT | 57.78% | 0.24746 | 2.235% | 2.264% |

Both pooled descriptive thresholds passed by small margins. BTC lost to
the naive calls on accuracy (54.44%) and zero return on MAE. No evidence
here establishes a persistent edge. Historical revisions, dependence across
pairs and adjacent dates, and a short evaluation window limit interpretation.
An independent calculation from original JSON matched all five predictors
and naive benchmarks within absolute tolerance 1e-12.

## Prospective record

Final fit used 2,115 labeled rows, Jan 16, 2025 through Dec 21, 2026.
The December 22 predictors had unknown labels. Three forecasts were recorded
at 03:02:26 UTC on December 23 with about 20h 57m remaining. All pending at
handoff. No live performance estimate. Inspect the local ledger for outcomes.

To reproduce the historical report without issuing or altering predictions,
run from the repository root on the machine holding this snapshot.

```bash
.venv/bin/python - <<'PY'
from pprint import pprint
from pandas.testing import assert_frame_equal
from src.market import load_market, replay
from src.forecasting import run_experiment
snapshot = "e81b52aa0d83424a9754afb093baff9d"
meta, frame = load_market(snapshot_id=snapshot)
assert_frame_equal(frame, replay(snapshot))
_, report = run_experiment(frame)
pprint(report)
PY
```

A new refresh produces a different snapshot. Never append replay output to the live ledger.

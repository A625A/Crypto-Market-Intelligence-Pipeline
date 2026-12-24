# Daily market experiment 0.1.0

Registered 2026-12-23 UTC before fitting. Does pooled market information lower probability and return errors against naive predictions? Score each BTCUSDT, ETHUSDT and SOLUSDT UTC candle t equally. Predict r = (close[t+1] − close[t]) / close[t] and y = 1 if r > 0, else 0. Forecast Up only for p > 0.5. A positive average return and a low probability of Up can coexist.

Use one frozen Binance snapshot per run (see the snapshot manifest for provenance and hashes). Starting with 730 completed days per asset, exclude 24 warm-up dates. Use one- and seven-day returns for momentum, 24-day volatility and relative candle range for dispersion, and one-day volume change for activity. Reject gaps, missing features or invalid values. No auxiliary data, random sampling, tuning or imputation.

## Historical validation

Hold out the last 90 **labeled feature dates** as three consecutive 30-day blocks. Keep all assets together. For each block fit once on all earlier dates (615, 645, 675 days respectively). At the first prediction close, the preceding day's label has just become observable. Each prediction uses only features through its own completed close. Historical replay assumes the archived final close was available then. This is a simulation, with potential data revision risk.

Fit StandardScaler on training rows only for each of logistic regression (L2, C=1, lbfgs) and Ridge (alpha=1). Use the same test rows for both and for pooled training Up frequency, constant 50% and zero return. No randomness. Record fold boundaries, counts and library version in the run report.

- Primary probability metric is Brier score, mean((p − y)²). Also report accuracy and mean negative natural log probability of the observed class, clipping p to [1e−15, 1−1e−15] for logs.
- Primary return metric is MAE, mean(|prediction − r|). Also report RMSE, the square root of mean squared error. Returns are fractions.
- Count a descriptive improvement separately per task only when the pooled primary loss is strictly below every corresponding benchmark. Inspect per-asset results for reversals. Correlated assets and adjacent dates preclude treating 270 rows as independent trials. No significance, profitability or causal claim.

## Prospective check

Stop after three validation fits per task and one final refit on all 705 labeled dates. Issue both models for the last unlabeled date regardless of historical rank. This tests the recording workflow. Live forecasts are the untouched forward check. Keep them separate from rolling historical results, which overlap across refreshes. Record actual issue delay because late forecasts have shorter remaining horizons. Revisit uncertainty using paired errors grouped by date in contiguous blocks once enough live dates accrue. Any tuning needs a new version and fresh prospective dates.

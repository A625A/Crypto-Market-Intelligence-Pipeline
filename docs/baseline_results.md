# Baseline model results

**Neither ridge model beats predicting a zero return.** With its default
strength, ridge has about 7% more squared error than the zero forecast. Tuning
with Optuna closes nearly all of that gap by shrinking the weights almost to zero.

## Setup

- **Target:** `target_return_next_1d`, for BTC, ETH and SOL.
- **Models:** two ridge regressions, one with `alpha=1.0` and one tuned (see below), on 25 price, volume, CoinGecko,
  macro and Fear & Greed features, fit on the three assets together. News is not used.
- **Validation:** expanding walk-forward. At least 365 training days, then
  30-day test blocks, always split by date across all assets. The last training
  day before each block is dropped because its label falls on the first test day.
- **Naive forecasts:** zero, each asset's past mean return, and persistence
  (tomorrow repeats today's return).
- **Test period:** 2025-11-30 to 2026-09-16, 291 days, 873 forecasts.

## Scores, all assets together

| Forecast | RMSE | MAE | R² vs zero | Direction accuracy |
|---|---|---|---|---|
| Ridge | 0.0310 | 0.0215 | -0.068 | 50.7% |
| Tuned ridge | 0.0300 | 0.0207 | -0.002 | 51.5% |
| Zero | 0.0300 | 0.0208 | 0 | 50.9% |
| Historical mean | 0.0300 | 0.0208 | -0.002 | 48.9% |
| Persistence | 0.0423 | 0.0300 | -0.986 | 50.3% |

Errors are fractional returns, so 0.03 means 3 percentage points. A zero
forecast always calls "non-up", so its direction accuracy is the share of
non-up days. R² against zero is negative for each asset, for both ridge models.

| Model | Compared with | Daily MSE improvement | t-statistic | Beats it (t > 2) |
|---|---|---|---|---|
| Ridge | Zero | -0.000061 | -2.33 | No |
| Ridge | Historical mean | -0.000059 | -2.28 | No |
| Ridge | Persistence | 0.000826 | 3.47 | Yes |
| Tuned ridge | Zero | -0.000002 | -0.62 | No |
| Tuned ridge | Historical mean | 0.0000003 | 0.15 | No |
| Tuned ridge | Persistence | 0.000886 | 3.83 | Yes |
| Tuned ridge | Ridge | 0.000060 | 2.34 | Yes |

Each day counts once in this test, because the three assets move together.

## Tuning

`alpha` sets how strongly the weights are pulled toward zero. In each
walk-forward step, Optuna tries 30 values between 0.01 and 1,000,000. It scores
them on the last 90 training days only, so it never sees the test block.

It chose about 960,000, near the top of the range, in 7 of the 10 steps. The
other three were between 1,500 and 3,600, far above the default of 1. At the top
of the range the model predicts almost the same small average return every day.
**This means these features gave little usable linear signal in this period.**
It does not rule out signal that a different model or other features could find.

Rows from 2026-09-18 on are excluded from every run (`HOLDOUT_START`). They are
kept for one final test, where a model must beat both zero and the untuned
ridge with t above 2. That period covers about 95 days, so it can only confirm a
large improvement. The market-only forecast in `src/forecasting.py`
was already validated on most of those days, so they are new to this model but not to the project.

## Which data and code this used

- **Raw files saved on 2026-09-18**, not a fresh download. That day's Binance
  candle was still open when it was saved, and the cleaner drops it.
- **Both data fixes are included:** CoinGecko values sit on the day they close,
  and the newest day keeps its candle features.
- An earlier run without the CoinGecko fix gave R² vs zero of -0.067 for ridge
  and -0.004 for tuned ridge, so the conclusion did not depend on it.

## One change made after the first run

The first run, before the CoinGecko fix, gave R² vs zero of -0.323. Most of that came from one forecast of
+40% for BTC on 2026-01-19, caused by CoinGecko reporting the previous day's
volume as 0.34 billion USD instead of tens of billions. Scaled inputs are now
clipped to 5 standard deviations. This setting was added after seeing
results, so treat the improvement from -0.323 to -0.067 as a data repair, not
as evidence of skill. The model lost to zero both ways. The holdout days were not used for this change.

## Repeated on a fresh download, 2026-12-26

The full run, `python -m src.run_pipeline`, was repeated with live downloads.
The conclusion is the same: **neither ridge model beats predicting zero.**

| Forecast | RMSE | R² vs zero | t-statistic against zero |
|---|---:|---:|---:|
| Ridge | 0.0276 | -0.089 | -2.43 |
| Tuned ridge | 0.0265 | -0.001 | -0.29 |
| Zero | 0.0265 | 0 | |

This run scores 193 days instead of 291. The download covers a fixed number of
recent days, so it now starts later, while the scored days still stop before
2026-09-18. These days overlap with the first run, so this shows that the
pipeline works from start to finish. It is not new evidence about the model.

## Limits

- CoinGecko's free plan covers one year, so its features are empty for most of
  the early training rows and filled with the training median.
- One period of 291 days covers few market conditions.
- Trading costs are not considered.
- Historical availability of CoinGecko and Fear & Greed values is assumed from
  their timestamps, not proven (see ADR 0001).

Reproduce with `python -m src.models.baseline` after building the dataset. A
fresh download covers a different window, so its numbers will differ.

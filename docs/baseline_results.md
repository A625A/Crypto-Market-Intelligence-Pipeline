# Baseline model results

**The ridge baseline does not beat predicting a zero return.** Its squared
error is about 7% higher than the zero forecast's, for each version of the data tested.

## Setup

- **Target:** `target_return_next_1d`, for BTC, ETH and SOL.
- **Model:** one ridge regression (`alpha=1.0`) on 25 price, volume, CoinGecko,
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
| Ridge | 0.0310 | 0.0213 | -0.067 | 51.0% |
| Zero | 0.0300 | 0.0208 | 0 | 50.9% |
| Historical mean | 0.0300 | 0.0208 | -0.002 | 48.9% |
| Persistence | 0.0423 | 0.0300 | -0.986 | 50.3% |

Errors are fractional returns, so 0.03 means 3 percentage points. A zero
forecast always calls "non-up", so its direction accuracy is the share of
non-up days. R² against zero is negative for each asset: BTC -0.108, ETH -0.056, SOL -0.058.

| Ridge against | Daily MSE improvement | t-statistic | Beats it (t > 2) |
|---|---|---|---|
| Zero | -0.000061 | -2.07 | No |
| Historical mean | -0.000059 | -2.02 | No |
| Persistence | 0.000827 | 3.38 | Yes |

Each day counts once in this test, because the three assets move together.

## Which data and code this used

- **Raw files saved on 2026-09-18**, not a fresh download. That day's Binance
  candle was still open when it was saved, so it was removed first. The cleaner
  on `main` would have accepted it as complete.
- **CoinGecko dates:** the table uses the cleaner on `main`, where CoinGecko
  values sit one day late. With the fix from pull request 5, R² vs zero is
  -0.068 and the t-statistic against zero is -2.33, so the conclusion is the same.
- **Newest-day candle fix:** not on `main` at the time of this run. It does not
  change these scores, because the newest day has no label. It does matter for
  forecasting tomorrow, which this baseline does not do.

## One change made after the first run

The first run gave R² vs zero of -0.323. Most of that came from one forecast of
+40% for BTC on 2026-01-19, caused by CoinGecko reporting the previous day's
volume as 0.34 billion USD instead of tens of billions. Scaled inputs are now
clipped to 5 standard deviations. This setting was added after seeing
results, so treat the improvement from -0.323 to -0.067 as a data repair, not
as evidence of skill. The model lost to zero both ways.

## Limits

- CoinGecko's free plan covers one year, so its features are empty for most of
  the early training rows and filled with the training median.
- One period of 291 days covers few market conditions.
- Trading costs are not considered.
- Historical availability of CoinGecko and Fear & Greed values is assumed from
  their timestamps, not proven (see ADR 0001).

Reproduce with `python -m src.models.baseline` after building the dataset. A
fresh download covers a different window, so its numbers will differ.

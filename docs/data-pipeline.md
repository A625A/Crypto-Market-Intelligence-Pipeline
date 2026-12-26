# The data pipeline, source by source

Four sources are downloaded, cleaned and turned into features, then joined into
one table with a row per coin and day. The [README](../README.md) has the short version.

## Binance

The Binance pipeline collects daily OHLCV data for:

- BTCUSDT
- ETHUSDT
- SOLUSDT

Outputs:

```text
data/processed/binance_ohlcv_clean.csv
data/processed/features/candle_features.parquet
```

## CoinGecko

CoinGecko is used for additional crypto market data.

Outputs:

```text
data/processed/coingecko_market_chart_clean.csv
data/processed/features/market_features.parquet
```

## FRED

The macro pipeline includes data such as:

- Treasury rates
- Federal Funds rate
- CPI
- Unemployment
- VIX
- Trade-weighted dollar data

One thing I wanted to be careful with here was **look-ahead bias**.

The pipeline uses FRED availability dates so historical rows do not automatically receive information that would only have become available later.

The feature step also includes things such as:

- Rate changes
- Yield-curve features
- VIX returns
- Dollar returns
- Rolling z-scores
- CPI changes
- Unemployment changes

Outputs:

```text
data/processed/fred_macro_clean.csv
data/processed/features/macro_features.parquet
```

## Sentiment

The project also uses the Alternative.me Fear & Greed Index.

The sentiment data is aligned by date with the market data and treated as a market-wide feature.

Outputs:

```text
data/processed/fear_greed_clean.csv
data/processed/features/sentiment_features.parquet
```

## Running the Pipelines

### Everything at once

```bash
python -m src.run_pipeline
```

This runs extract, clean, features, the combined dataset and the baseline model
in order. It needs `FRED_API_KEY` and `COINGECKO_API_KEY`, checks both before
downloading, and stops at the first step that fails. News is not included.
The sections below run one source at a time.

### Binance

```bash
python -m src.extractors.binance
python -m src.transformers.clean_binance_ohlcv
python -m src.features.candle_features
```

### CoinGecko

```bash
python -m src.extractors.coingecko
python -m src.transformers.clean_coingecko_market_chart
python -m src.features.market_features
```

### FRED

```bash
python -m src.extractors.fred_macro
python -m src.transformers.clean_fred_macro
python -m src.features.macro_features
```

### Fear & Greed

```bash
python -m src.extractors.fear_greed
python -m src.transformers.clean_greed_fear
python -m src.features.sentiment_features
```

### Combined modeling dataset

After generating all four feature tables:

```bash
python -m src.features.modeling_dataset
# Optional strict return threshold: 0.02 means greater than 2%.
python -m src.features.modeling_dataset --return-threshold 0.02
```

Output: `data/processed/modeling_dataset.parquet`. Use `--output PATH` to save
elsewhere. The Python `create_modeling_dataset(...)` function also accepts paths
for all four feature tables, cleaned Binance prices, and the raw FRED JSON.
Default paths are anchored to the repository root.

Each row is keyed by `symbol` and `date` (a timezone-naive timestamp representing
a UTC calendar date). Forecasts are made **after that day's candle closes**.
The clean Binance price grid determines the rows; candle, market, and sentiment
features join by asset and date, while global macro features join by date.
Joins validate cardinality and reject duplicate normalized keys, unknown assets,
conflicting feature names, invalid values, and stale candle closing prices.
Internal gaps in an asset's price history or the daily macro table are errors;
different asset listing dates are allowed. Current-day candles are rejected.

Macro provenance is checked on every file build: the builder replays the existing
cleaner and feature calculations from raw FRED **initial-release** observations
(`output_type=4`), using `realtime_start` as the availability date. The saved macro
table must match that history with its existing one-calendar-day lag. A release
on day `t` first enters features on `t+1`; the join applies no additional lag.
Revised/current-vintage raw data and stale or unlagged macro tables fail before
the output is replaced. `macro_information_date` records the information cutoff
for the joined macro row, not the observation month or each series' release date.
The lower-level `build_modeling_dataset(...)` accepts in-memory frames and assumes
the caller has already verified macro provenance; use the file builder for the
full check.

Missing source coverage and rolling warm-up values stay null. There is no
backfill, interpolation, zero fill, or imputation across assets. Macro values are
carried forward only by the upstream release-aware cleaner; the combined step
does not extrapolate beyond the macro table. `has_candle_features`,
`has_market_features`, `has_macro_features`, and `has_sentiment_features` indicate
whether a source row matched (not whether all its values are populated).
`missing_feature_count` counts null numeric predictors, excluding targets and
audit fields. The candle builder omits incomplete warm-up rows. The latest valid predictors
survive even when no target exists. Rebuild older candle features to adopt this change.

Targets are rebuilt from cleaned prices using an exact same-asset `date + 1 day`
lookup; legacy future-price columns from the candle table are discarded:

| Column | Definition |
|---|---|
| `target_return_next_1d` | `(close[t+1] - close[t]) / close[t]` |
| `target_direction_next_1d` | `1` when next-day return is positive, otherwise `0` |
| `target_above_threshold_next_1d` | `1` when next-day return is strictly above the threshold (default `0.01`), otherwise `0` |

Returns are fractions, not percentages. Binary targets use nullable integers;
all targets remain null where the next day's close is unavailable. The threshold
and timing convention are stored in the Parquet pandas metadata (`df.attrs`).
The output retains both historical training candidates and final unlabeled rows.
For training, select one target, remove rows missing that label, and **exclude
every `target_*` column from predictors**. Split chronologically before fitting
any imputer or scaler; also keep training labels' next-day dates before the
validation boundary. Retaining missing features avoids silently discarding
history when sources have different coverage.

### Baseline model

```bash
python -m src.models.baseline
```

A ridge regression predicts next-day returns from the combined dataset and is
compared with naive forecasts using walk-forward validation. **It does not beat
predicting zero.** See [the results](baseline_results.md). Forecasts and
scores are saved in `data/processed/baseline/`.

## Safeguards

Combined-dataset tests cover duplicate keys, missing dates and source coverage,
asset isolation, join cardinality, exact targets, null final labels, future-price
perturbations, release-date leakage, raw FRED provenance, and Parquet output.

Run the module commands above from the repository root. You can also run an
individual script by its full path from an editor or another directory: default
data paths are anchored to the project folder. Extractors and feature builders
create their output directories under `data/` when needed; generated datasets
are ignored by Git.

FRED requests initial-release observations and release dates within the requested
two-year window. If any required series fails, extraction exits with an error
and leaves the previous raw file unchanged.

New FRED downloads freeze the UTC collection day. Older matching vintage
bounds provide the same cutoff. Legacy inputs without either signal warn and
still use the run date. The standalone Binance CSV records a conservative
request start per asset. Old undated files lose the unprovable final candle
on replay. The dashboard uses independent immutable snapshots.

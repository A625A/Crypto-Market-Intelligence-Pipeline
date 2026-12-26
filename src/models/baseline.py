"""
Baseline model for next-day BTC, ETH and SOL returns.

Two ridge regressions, one with a default strength and one tuned with Optuna,
are fit on all three assets together and compared with naive forecasts. Validation is walk-forward: train on the past, forecast the
next 30 days, move forward, repeat. Settings were fixed before the first run on
real data, except MAX_STANDARD_DEVIATIONS (see docs/baseline_results.md).
"""

import logging
from pathlib import Path

import numpy as np
import optuna
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler


logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_PATH = PROJECT_ROOT / "data/processed/modeling_dataset.parquet"
OUTPUT_DIR = PROJECT_ROOT / "data/processed/baseline"

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
TARGET = "target_return_next_1d"
MIN_TRAIN_DAYS = 365
TEST_DAYS = 30
MAX_STANDARD_DEVIATIONS = 5
SEARCH_DAYS = 90
SEARCH_TRIALS = 30

# Rows from this day on are kept for one final test. Every look at them while
# still changing the model would make that test easier to pass by luck.
HOLDOUT_START = pd.Timestamp("2026-09-18")
NAIVE_MODELS = ["zero", "historical_mean", "persistence"]

# Changes, ratios and bounded values only. Price and market-cap levels differ
# by asset and drift over time, so a linear model would mostly learn the asset
# or the period instead of a repeatable relationship.
FEATURES = [
    "return_1d", "return_3d", "return_7d", "return_14d", "return_30d",
    "volatility_12d", "volatility_24d", "volatility_72d",
    "high_low_range", "open_close_range", "upper_wick", "lower_wick",
    "volume_change_1d", "volume_zscore_24d",
    "market_cap_change_1d", "total_volume_change_1d", "volume_to_market_cap",
    "us_10y_change_7d", "yield_spread_change_7d", "vix_return_1d",
    "vix_zscore_30d", "dollar_return_7d",
    "fear_greed_value", "fear_greed_change_1d", "fear_greed_change_7d",
]


def select_labeled_rows(dataset: pd.DataFrame) -> pd.DataFrame:
    """Keep rows with a known next-day return, after the rolling warm-up."""
    required = {"symbol", "date", "has_candle_features", TARGET, *FEATURES}
    missing = required - set(dataset.columns)
    if missing:
        raise ValueError(f"Missing dataset columns: {sorted(missing)}")

    rows = dataset[dataset["has_candle_features"] & dataset[TARGET].notna()]
    missing_symbols = set(SYMBOLS) - set(rows["symbol"])
    if missing_symbols:
        raise ValueError(f"No usable rows for: {sorted(missing_symbols)}")
    return rows.sort_values(["date", "symbol"]).reset_index(drop=True)


def make_folds(
    dates: pd.Series, min_train_days: int = MIN_TRAIN_DAYS,
) -> list[tuple[pd.DatetimeIndex, pd.DatetimeIndex]]:
    """Split by date, so the three assets always share the same fold.

    The label of day t is only known at the close of t + 1. The last training
    day is therefore dropped, which keeps every training label strictly before
    the first test day.
    """
    dates = pd.DatetimeIndex(dates.unique()).sort_values()
    if len(dates) <= min_train_days:
        raise ValueError(
            f"Not enough history: {len(dates)} days, need more than {min_train_days}."
        )
    folds = []
    for start in range(min_train_days, len(dates), TEST_DAYS):
        test_dates = dates[start:start + TEST_DAYS]
        train_dates = dates[dates + pd.Timedelta(days=1) < test_dates[0]]
        folds.append((train_dates, test_dates))
    return folds


def make_search_folds(dates: pd.Series) -> list[tuple[pd.DatetimeIndex, pd.DatetimeIndex]]:
    """Use the same splitting rule inside a training window, on its last 90 days."""
    return make_folds(dates, min_train_days=dates.nunique() - SEARCH_DAYS)


def make_model(alpha: float = 1.0):
    """A larger alpha pulls the weights harder toward zero.

    The imputer and scaler are fit inside each fold, on training rows only.

    CoinGecko's free plan covers one year, so its features can be empty for a
    whole early training window. Those columns are kept as constants.

    Scaled inputs are clipped because a linear model has no upper limit: one
    wrong CoinGecko volume was 240 standard deviations out and alone produced
    a +40% BTC forecast.
    """
    return make_pipeline(
        SimpleImputer(strategy="median", keep_empty_features=True),
        StandardScaler(),
        FunctionTransformer(np.clip, kw_args={
            "a_min": -MAX_STANDARD_DEVIATIONS, "a_max": MAX_STANDARD_DEVIATIONS,
        }),
        Ridge(alpha=alpha),
    )


def fit_tuned_model(train: pd.DataFrame):
    """Return a model fit on all of `train`, with settings chosen from `train` alone.

    Pass only rows whose returns are already known on the forecast day. Each
    candidate is trained on the earlier days and scored by squared error on the
    last 90 days. The seed is fixed, so the same rows always give the same model.
    """
    folds = [
        (train[train["date"].isin(train_dates)], train[train["date"].isin(test_dates)])
        for train_dates, test_dates in make_search_folds(train["date"])
    ]

    def squared_error(trial: optuna.Trial) -> float:
        # The range runs from almost no shrinkage to weights of nearly zero.
        model = make_model(trial.suggest_float("alpha", 1e-2, 1e6, log=True))
        errors = [
            model.fit(past[FEATURES], past[TARGET]).predict(later[FEATURES]) - later[TARGET]
            for past, later in folds
        ]
        return float((np.concatenate(errors) ** 2).mean())

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    study = optuna.create_study(sampler=optuna.samplers.TPESampler(seed=0))
    study.optimize(squared_error, n_trials=SEARCH_TRIALS)
    logger.info("Best settings: %s", study.best_params)
    return make_model(**study.best_params).fit(train[FEATURES], train[TARGET])


def walk_forward(rows: pd.DataFrame) -> pd.DataFrame:
    """Return one out-of-sample forecast per asset and test day, for every model."""
    predictions = []
    for train_dates, test_dates in make_folds(rows["date"]):
        train = rows[rows["date"].isin(train_dates)]
        test = rows[rows["date"].isin(test_dates)]

        result = test[["symbol", "date"]].copy()
        result["actual"] = test[TARGET]
        result["ridge"] = make_model().fit(train[FEATURES], train[TARGET]).predict(test[FEATURES])
        result["tuned_ridge"] = fit_tuned_model(train).predict(test[FEATURES])
        result["zero"] = 0.0
        result["historical_mean"] = test["symbol"].map(train.groupby("symbol")[TARGET].mean())
        result["persistence"] = test["return_1d"]
        predictions.append(result)
        logger.info("Trained on %s rows to %s, tested %s to %s", len(train),
                    train_dates[-1].date(), test_dates[0].date(), test_dates[-1].date())
    return pd.concat(predictions, ignore_index=True)


def score_predictions(predictions: pd.DataFrame) -> pd.DataFrame:
    """Score each model per asset and overall. Errors are fractional returns."""
    groups = [("ALL", predictions), *predictions.groupby("symbol")]
    scores = []
    for symbol, group in groups:
        for model in ["ridge", "tuned_ridge", *NAIVE_MODELS]:
            errors = group[model] - group["actual"]
            scores.append({
                "symbol": symbol,
                "model": model,
                "n": len(group),
                "rmse": np.sqrt((errors ** 2).mean()),
                "mae": errors.abs().mean(),
                # Above 0 means smaller squared errors than always predicting zero.
                "r2_vs_zero": 1 - (errors ** 2).sum() / (group["actual"] ** 2).sum(),
                "direction_accuracy": ((group[model] > 0) == (group["actual"] > 0)).mean(),
            })
    return pd.DataFrame(scores)


def compare_models(predictions: pd.DataFrame, model: str, references: list[str]) -> pd.DataFrame:
    """Check whether a model's advantage is larger than day-to-day noise.

    BTC, ETH and SOL move together, so errors are averaged per day first and
    each day counts once. A t-statistic above 2 is required to claim a win.
    """
    squared_errors = predictions[[model, *references]].sub(predictions["actual"], axis=0) ** 2
    daily = squared_errors.groupby(predictions["date"]).mean()
    comparison = []
    for reference in references:
        improvement = daily[reference] - daily[model]
        t_stat = improvement.mean() / (improvement.std() / np.sqrt(len(improvement)))
        comparison.append({
            "model": model,
            "reference": reference,
            "days": len(improvement),
            "mse_improvement": improvement.mean(),
            "t_stat": t_stat,
            "beats": t_stat > 2,
        })
    return pd.DataFrame(comparison)


def run_baseline(input_path: Path = INPUT_PATH, output_dir: Path = OUTPUT_DIR) -> pd.DataFrame:
    """Validate the baseline on the saved dataset and store forecasts and scores."""
    input_path, output_dir = Path(input_path), Path(output_dir)
    if not input_path.exists():
        raise FileNotFoundError(
            f"Modeling dataset not found: {input_path}. Run python -m src.run_pipeline first."
        )
    dataset = pd.read_parquet(input_path)
    rows = select_labeled_rows(dataset[dataset["date"] < HOLDOUT_START])
    logger.info("Rows from %s on are held out for the final test.", HOLDOUT_START.date())
    predictions = walk_forward(rows)
    scores = score_predictions(predictions)
    comparison = pd.concat([
        compare_models(predictions, "ridge", NAIVE_MODELS),
        compare_models(predictions, "tuned_ridge", [*NAIVE_MODELS, "ridge"]),
    ], ignore_index=True)

    output_dir.mkdir(parents=True, exist_ok=True)
    predictions.to_parquet(output_dir / "predictions.parquet", index=False)
    scores.to_csv(output_dir / "metrics.csv", index=False)
    comparison.to_csv(output_dir / "comparison.csv", index=False)

    logger.info("Walk-forward scores:\n%s", scores.round(4).to_string(index=False))
    logger.info("Models against references:\n%s", comparison.to_string(index=False))
    for model, group in comparison.groupby("model"):
        lost = group.loc[~group["beats"], "reference"].tolist()
        logger.info("%s does NOT reliably beat: %s", model, ", ".join(lost) or "none, it beats all")
    logger.info("Saved results to %s", output_dir)
    return scores


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    run_baseline()

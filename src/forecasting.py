"""Fit market-only daily models and score chronological validation predictions."""

import numpy as np
import pandas as pd
import sklearn
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.features.modeling_dataset import add_targets
from src.market import FEATURES, SYMBOLS


MODEL_VERSION = "0.1.0"
TARGET = "target_return_next_1d"


def fit_models(train: pd.DataFrame):
    """Each scaler learns only from rows whose labels have become observable."""
    direction = make_pipeline(StandardScaler(), LogisticRegression(solver="lbfgs"))
    returns = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    direction.fit(train[FEATURES], train[TARGET] > 0)
    returns.fit(train[FEATURES], train[TARGET])
    return direction, returns


def predict(models, rows: pd.DataFrame) -> pd.DataFrame:
    direction, returns = models
    result = rows[["symbol", "open_time"]].copy()
    result["probability_up"] = direction.predict_proba(rows[FEATURES])[:, 1]
    result["expected_return"] = returns.predict(rows[FEATURES])
    return result


def walk_forward(labeled: pd.DataFrame) -> tuple[pd.DataFrame, list]:
    """All assets share a fold. At the first test close the prior label is known."""
    dates = pd.DatetimeIndex(labeled["open_time"].unique()).sort_values()
    if len(dates) <= 90:
        raise ValueError("Need training data before the 90-day validation window.")

    predictions = []
    folds = []
    for start in range(len(dates) - 90, len(dates), 30):
        block = dates[start:start + 30]
        train = labeled[labeled["open_time"] < block[0]]
        test = labeled[labeled["open_time"].isin(block)]
        result = predict(fit_models(train), test)
        result["frequency"] = (train[TARGET] > 0).mean()
        result[TARGET] = test[TARGET]
        predictions.append(result)
        folds.append({
            "training_end": dates[start - 1].date().isoformat(),
            "training_count": len(train),
            "validation_start": block[0].date().isoformat(),
            "validation_end": block[-1].date().isoformat(),
            "validation_count": len(test),
        })
    return pd.concat(predictions, ignore_index=True), folds


def score_predictions(rows: pd.DataFrame) -> list[dict]:
    """Return errors are in fractional units, just like the target."""
    actual = rows[TARGET].to_numpy()
    up = actual > 0
    scores = []
    for name, p, r in [
        ("Logistic + Ridge", rows["probability_up"].to_numpy(), rows["expected_return"].to_numpy()),
        ("Historical frequency", rows["frequency"].to_numpy(), None),
        ("50% probability", 0.5, None),
        ("Zero return", None, 0.0),
    ]:
        row = dict(model=name, n=len(rows), accuracy=None, brier=None, log_loss=None,
                   mae=None, rmse=None)
        if p is not None:
            observed_probability = np.where(up, p, 1 - p)
            row["accuracy"] = float(np.mean((p > 0.5) == up))
            row["brier"] = float(np.mean((p - up) ** 2))
            row["log_loss"] = float(-np.log(np.clip(observed_probability, 1e-15, 1 - 1e-15)).mean())
        if r is not None:
            row["mae"] = float(np.abs(r - actual).mean())
            row["rmse"] = float(np.sqrt(np.mean((r - actual) ** 2)))
        scores.append(row)
    return scores


def run_experiment(features: pd.DataFrame) -> tuple[list[dict], dict]:
    """Validate on earlier dates, then refit for the latest complete UTC day."""
    ordered = features.sort_values(["open_time", "symbol"])
    rows = add_targets(ordered)
    latest = rows["open_time"].max()
    labeled = rows[rows["open_time"] < latest]
    current = rows[rows["open_time"] == latest]
    if (set(current["symbol"]) != set(SYMBOLS)
            or labeled[TARGET].isna().any()
            or not rows.groupby("open_time").size().eq(len(SYMBOLS)).all()):
        raise ValueError("Expected a complete daily panel for all forecast assets.")

    validation, folds = walk_forward(labeled)
    report = {
        "training_start": labeled["open_time"].min().date().isoformat(),
        "training_end": labeled["open_time"].max().date().isoformat(),
        "training_count": len(labeled),
        "sklearn_version": sklearn.__version__,
        "folds": folds,
        "metrics": score_predictions(validation),
        "by_symbol": {symbol: score_predictions(group)
                      for symbol, group in validation.groupby("symbol")},
    }
    predictions = predict(fit_models(labeled), current)
    return predictions.drop(columns="open_time").to_dict("records"), report

"""Test whether years of extra prices improve the up or down call.

What matters most: some years stay untouched. Four recipes compete on the
practice years, and only the winner is tried on the exam years, once.

The plan and results are in docs/evaluation/longer-history.md.
"""

import logging

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.direction_signal import range_of_mean
from src.extractors.binance_history import HISTORY_PATH
from src.features.candle_features import add_candle_features
from src.features.modeling_dataset import add_targets
from src.market import FEATURES


logger = logging.getLogger(__name__)
PRACTICE = ("2019-01-01", "2022-12-31")
EXAM = ("2023-01-01", "2024-12-23")
REFIT_DAYS = 30
TARGET = "target_return_next_1d"
TRENDS = [*FEATURES, "return_30d", "return_90d"]


def _logistic():
    return make_pipeline(StandardScaler(), LogisticRegression())


def _trees():
    return HistGradientBoostingClassifier(
        max_depth=3, learning_rate=0.05, max_iter=100, min_samples_leaf=100, random_state=0)


# Name: model, inputs, and how many past days it learns from (None means all).
RECIPES = {
    "Two years": (_logistic, FEATURES, 730),
    "All years": (_logistic, FEATURES, None),
    "All years with trends": (_logistic, TRENDS, None),
    "Trees with trends": (_trees, TRENDS, None),
}


def build_rows(candles: pd.DataFrame) -> pd.DataFrame:
    """One row per coin and day: the inputs, and whether the next day went up."""
    coins = [add_candle_features(coin).assign(return_90d=coin["close"].pct_change(90))
             for _, coin in candles.groupby("symbol")]
    rows = add_targets(pd.concat(coins, ignore_index=True)).dropna(subset=[*TRENDS, TARGET])
    rows["up"] = rows[TARGET] > 0
    return rows[["symbol", "open_time", "up", *TRENDS]].sort_values(["open_time", "symbol"])


def score_recipes(rows: pd.DataFrame, period: tuple[str, str], names) -> pd.DataFrame:
    """Score recipes on every day of a period, next to the simple guess."""
    start, end = (pd.Timestamp(day, tz="UTC") for day in period)
    blocks = []
    for first in pd.date_range(start, end, freq=f"{REFIT_DAYS}D"):
        last = min(first + pd.Timedelta(days=REFIT_DAYS - 1), end)
        train = rows[rows["open_time"] < first]
        test = rows[rows["open_time"].between(first, last)]
        chances = {"Simple guess": np.full(len(test), train["up"].mean())}
        for name in names:
            model, columns, days = RECIPES[name]
            recent = train if days is None else train[
                train["open_time"] >= first - pd.Timedelta(days=days)]
            fitted = model().fit(recent[columns], recent["up"])
            chances[name] = fitted.predict_proba(test[columns])[:, 1]
        blocks.append(test[["open_time", "up"]].assign(**chances))
    result = pd.concat(blocks)

    up = result["up"]
    simple_error = (result["Simple guess"] - up) ** 2
    scores = {"Simple guess": {"brier": simple_error.mean(), "right": max(up.mean(), 1 - up.mean())}}
    for name in names:
        error = (result[name] - up) ** 2
        # The coins move together, so each day counts once.
        low, high = range_of_mean((simple_error - error).groupby(result["open_time"]).mean().to_numpy())
        scores[name] = {"brier": error.mean(), "right": ((result[name] > 0.5) == up).mean(),
                        "low": low, "high": high}
    return pd.DataFrame(scores).T.assign(coin_days=len(result))


def pick_winner(practice: pd.DataFrame) -> str | None:
    """The best recipe, or None when the simple guess did better than all of them."""
    best = practice["brier"].idxmin()
    return None if best == "Simple guess" else best


def passes_exam(exam: pd.DataFrame, name: str) -> bool:
    return bool(exam.loc[name, "low"] > 0
                and exam.loc[name, "right"] > exam.loc["Simple guess", "right"])


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    history = build_rows(pd.read_parquet(HISTORY_PATH))
    practice_scores = score_recipes(history, PRACTICE, RECIPES)
    logger.info("Practice\n%s", practice_scores.round(4).to_string())
    winner = pick_winner(practice_scores)
    if winner is None:
        logger.info("No recipe beat the simple guess, so the exam years stay unused.")
    else:
        exam_scores = score_recipes(history, EXAM, [winner])
        logger.info("Exam\n%s", exam_scores.round(4).to_string())
        logger.info("Passes: %s", passes_exam(exam_scores, winner))

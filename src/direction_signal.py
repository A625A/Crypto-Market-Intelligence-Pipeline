"""Test whether a new signal helps call if a coin goes up or down tomorrow.

What matters most: a fair comparison. The dashboard's model is scored on the
same days twice, with prices only and with the signal added, so any difference
comes from the signal.

Callers bring a table of daily values and get one verdict. The training
schedule, the held-out days and the statistics stay in this file, so Fear &
Greed and news are judged by the same rules.
"""

import logging
from pathlib import Path
from typing import NamedTuple

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.extractors.gdelt_news import NEWS_PATH
from src.features.modeling_dataset import add_targets
from src.features.sentiment_features import add_fear_greed_features
from src.market import FEATURES, load_market


logger = logging.getLogger(__name__)
FEAR_GREED_PATH = Path(__file__).resolve().parents[1] / "data/processed/fear_greed_clean.csv"
HOLDOUT_START = pd.Timestamp("2026-09-18", tz="UTC")  # Kept for one final test.
TRAIN_DAYS = 270
REFIT_DAYS = 30
BLOCK_DAYS = 14
TARGET = "target_return_next_1d"


class SignalScore(NamedTuple):
    helps: bool
    days: int
    brier_without: float  # Lower is better. Always saying 50% scores 0.25.
    brier_with: float
    low: float  # 95% range of the improvement. Above zero means better.
    high: float
    accuracy_without: float
    accuracy_with: float
    accuracy_not_up: float  # Always answering "not up".


def score_signal(prices: pd.DataFrame, signal: pd.DataFrame) -> SignalScore:
    """Compare direction forecasts with and without the signal.

    `prices` is the table from market.load_market(). `signal` has a `date`
    column and one or more value columns, known by the end of that day. Add a
    `symbol` column if each coin has its own values. Days without a signal are
    left out of both forecasts.
    """
    columns = [column for column in signal if column not in ("symbol", "date")]
    keys = ["open_time", "symbol"] if "symbol" in signal else ["open_time"]
    signal = signal.assign(open_time=pd.to_datetime(signal["date"], utc=True)).drop(columns="date")

    # Cut first: the last day left has no known next day, so it drops out too.
    known = add_targets(prices[prices["open_time"] < HOLDOUT_START])
    rows = known.merge(signal, on=keys, validate="many_to_one")
    rows = rows.dropna(subset=[TARGET, *columns]).sort_values(["open_time", "symbol"])

    dates = rows["open_time"].drop_duplicates()
    if len(dates) <= TRAIN_DAYS:
        raise ValueError(f"The signal covers {len(dates)} days. Need more than {TRAIN_DAYS}.")

    tested = []
    for start in range(TRAIN_DAYS, len(dates), REFIT_DAYS):
        block = dates.iloc[start:start + REFIT_DAYS]
        train = rows[rows["open_time"] < block.iloc[0]]
        test = rows[rows["open_time"].isin(block)]
        tested.append(pd.DataFrame({
            "open_time": test["open_time"],
            "up": test[TARGET] > 0,
            "without": _chances(train, test, FEATURES),
            "with": _chances(train, test, [*FEATURES, *columns]),
        }))
    result = pd.concat(tested)

    error_without = (result["without"] - result["up"]) ** 2
    error_with = (result["with"] - result["up"]) ** 2
    # The coins move together, so each day counts once.
    daily_gain = (error_without - error_with).groupby(result["open_time"]).mean()
    low, high = _range_of_mean(daily_gain.to_numpy())
    return SignalScore(
        helps=bool(low > 0 and error_with.mean() < 0.25),
        days=len(daily_gain),
        brier_without=float(error_without.mean()),
        brier_with=float(error_with.mean()),
        low=low,
        high=high,
        accuracy_without=float(((result["without"] > 0.5) == result["up"]).mean()),
        accuracy_with=float(((result["with"] > 0.5) == result["up"]).mean()),
        accuracy_not_up=float((~result["up"]).mean()),
    )


def _chances(train, test, columns):
    """The same direction model as forecasting.py, with a choice of columns."""
    model = make_pipeline(StandardScaler(), LogisticRegression())
    model.fit(train[columns], train[TARGET] > 0)
    return model.predict_proba(test[columns])[:, 1]


def _range_of_mean(values):
    """95% range from resampling two-week blocks, since nearby days are alike."""
    rng = np.random.default_rng(0)
    count = int(np.ceil(len(values) / BLOCK_DAYS))
    starts = rng.integers(0, len(values) - BLOCK_DAYS + 1, size=(5000, count))
    picks = (starts[:, :, None] + np.arange(BLOCK_DAYS)).reshape(5000, -1)[:, :len(values)]
    low, high = np.quantile(values[picks].mean(axis=1), [0.025, 0.975])
    return float(low), float(high)


def fear_greed_signal(path: Path = FEAR_GREED_PATH) -> pd.DataFrame:
    """Today's Fear & Greed value and its change over a week."""
    features = add_fear_greed_features(pd.read_csv(path))
    return features[["date", "fear_greed_value", "fear_greed_change_7d"]]


def news_signal(path: Path = NEWS_PATH) -> pd.DataFrame:
    """Is crypto news better, or louder, than in the 7 days before?"""
    news = pd.read_csv(path, parse_dates=["date"]).set_index("date")
    news = news.asfreq("D")  # A day GDELT missed stays empty instead of closing up.
    tone = news["crypto_tone"]
    share = news["crypto_articles"] / news["articles"]

    def past_week(values):
        return values.shift(1).rolling(7, min_periods=4).mean()

    return pd.DataFrame({
        "news_tone_change": tone - past_week(tone),
        "news_share_change": share / past_week(share) - 1,
    }).reset_index()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    _, market = load_market()
    for source, signal in [("Fear & Greed", fear_greed_signal()), ("News", news_signal())]:
        logger.info("%s", source)
        for name, value in score_signal(market, signal)._asdict().items():
            logger.info("  %s: %s", name, value)

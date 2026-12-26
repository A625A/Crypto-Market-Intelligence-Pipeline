"""Test whether the VIX and Fear & Greed improve the move size guess.

What matters most: credit goes to the clues only if they earned it. A model can
beat the plain 7-day average just by being a model. So the same model is also
scored without the clues, as the control group.

Callers bring prices and a table of daily clues, and get one verdict.
"""

import logging
from pathlib import Path
from typing import NamedTuple

import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.direction_signal import (
    FEAR_GREED_PATH, HOLDOUT_START, REFIT_DAYS, TARGET, TRAIN_DAYS, range_of_mean,
)
from src.features.macro_features import OUTPUT_PATH as MACRO_PATH
from src.features.modeling_dataset import add_targets
from src.market import load_market


logger = logging.getLogger(__name__)
WEEK = 7  # The same week as move_size.py.


class ClueScore(NamedTuple):
    helps: bool
    days: int
    miss_average: float  # A. The dashboard's 7-day average. Misses are fractions.
    miss_model: float  # B. The model without the clues.
    miss_clues: float  # C. The model with the clues.
    gain_over_average: tuple[float, float]  # 95% range. Above zero means C is better.
    gain_over_model: tuple[float, float]


def score_clues(prices: pd.DataFrame, clues: pd.DataFrame) -> ClueScore:
    """Compare the three guesses on the same past days.

    `prices` is the table from market.load_market(). `clues` has a `date` column
    and one or more value columns, known by the end of that day.
    """
    names = [column for column in clues if column != "date"]
    rows = _line_up(prices, clues).dropna(subset=["week", "next_size", *names])
    dates = rows["open_time"].drop_duplicates()
    if len(dates) <= TRAIN_DAYS:
        raise ValueError(f"The clues cover {len(dates)} days. Need more than {TRAIN_DAYS}.")

    tested = []
    for start in range(TRAIN_DAYS, len(dates), REFIT_DAYS):
        block = dates.iloc[start:start + REFIT_DAYS]
        train = rows[rows["open_time"] < block.iloc[0]]
        test = rows[rows["open_time"].isin(block)]
        tested.append(pd.DataFrame({
            "open_time": test["open_time"],
            "average": (test["week"] - test["next_size"]).abs(),
            "model": (_guess(train, test, ["week"]) - test["next_size"]).abs(),
            "clues": (_guess(train, test, ["week", *names]) - test["next_size"]).abs(),
        }))
    # The coins move together, so each day counts once.
    daily = pd.concat(tested).groupby("open_time").mean()
    over_average = range_of_mean((daily["average"] - daily["clues"]).to_numpy())
    over_model = range_of_mean((daily["model"] - daily["clues"]).to_numpy())
    return ClueScore(
        helps=over_average[0] > 0 and over_model[0] > 0,
        days=len(daily),
        miss_average=float(daily["average"].mean()),
        miss_model=float(daily["model"].mean()),
        miss_clues=float(daily["clues"].mean()),
        gain_over_average=over_average,
        gain_over_model=over_model,
    )


def _line_up(prices, clues):
    """Put each day's 7-day average and clues beside the size of the next day's move."""
    # Cut first: the last day left has no known next day, so it drops out too.
    rows = add_targets(prices[prices["open_time"] < HOLDOUT_START])
    rows = rows.sort_values(["open_time", "symbol"])
    rows["next_size"] = rows[TARGET].abs()
    rows["week"] = rows.groupby("symbol")["return_1d"].transform(
        lambda moves: moves.abs().rolling(WEEK).mean()
    )
    clues = clues.assign(open_time=pd.to_datetime(clues["date"], utc=True)).drop(columns="date")
    return rows.merge(clues, on="open_time", validate="many_to_one")


def _guess(train, test, columns):
    model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    model.fit(train[columns], train["next_size"])
    return model.predict(test[columns])


def fear_clues(macro_path: Path = MACRO_PATH, fear_greed_path: Path = FEAR_GREED_PATH) -> pd.DataFrame:
    """The VIX and Fear & Greed for each day. The macro table already lags the VIX by a day."""
    vix = pd.read_parquet(macro_path, columns=["date", "vix_close"])
    mood = pd.read_csv(fear_greed_path, usecols=["date", "fear_greed_value"])
    vix["date"], mood["date"] = pd.to_datetime(vix["date"]), pd.to_datetime(mood["date"])
    return vix.merge(mood, on="date", validate="one_to_one")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    _, market = load_market()
    for name, value in score_clues(market, fear_clues())._asdict().items():
        logger.info("%s: %s", name, value)

"""Give a price range that tomorrow's close should land in 8 times out of 10.

What matters most: the stated chance has to be true, on calm days and wild ones.
So the width comes from how far the price really strayed on past days.

Callers get two prices and the chance. The recipe stays in this file, and
docs/evaluation/price-range.md shows how it was chosen and tested.
"""

from typing import NamedTuple

import pandas as pd

CHANCE = 0.8
WEEK, YEAR = 7, 365
MEMORY = 300  # Days used to set the width. Two years of prices leave room for this many.


class PriceRange(NamedTuple):
    low: float
    high: float
    chance: float  # 0.8 means 8 closes in 10 should land inside.


def predict_price_range(prices: pd.DataFrame, symbol: str) -> PriceRange | None:
    """Return the range for one coin's next close, or None without enough past days.

    `prices` is the table from market.load_market(), oldest day first.
    """
    coin = prices[prices["symbol"] == symbol]
    close, reach = coin["close"].iloc[-1], daily_reach(coin["return_1d"]).iloc[-1]
    if pd.isna(reach):
        return None
    return PriceRange(close * (1 - reach), close * (1 + reach), CHANCE)


def daily_reach(moves: pd.Series) -> pd.Series:
    """How far the next close may stray, as a fraction, seen from the end of each day."""
    sizes = moves.abs()
    # One week alone overreacts and one year alone is too slow, so take half of each.
    typical = (sizes.rolling(WEEK).mean() + sizes.rolling(YEAR).mean()) / 2
    needed = sizes / typical.shift(1)  # How many typical moves each day really took.
    return typical * needed.rolling(MEMORY).quantile(CHANCE)

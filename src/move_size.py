"""Guess how big each coin's move will be tomorrow, whichever way it goes.

What matters most: the guess may only use days that have already closed.
market.py keeps that promise, because its price table never holds an open day.

Callers get a size and a label. How they are worked out stays in this file,
so a better method can replace this one without changing the dashboard.
"""

from typing import NamedTuple

import pandas as pd


class MoveSize(NamedTuple):
    size: float  # A fraction like the other returns here, so 0.021 means 2.1%.
    label: str  # "low", "mid" or "high", judged against the coin's own past year.


def predict_move_size(prices: pd.DataFrame, symbol: str) -> MoveSize:
    """Return the size and label of tomorrow's move for one coin.

    `prices` is the table from market.load_market(), oldest day first. Its
    `return_1d` column holds each day's move, and falls are negative.
    """
    moves = prices.loc[prices["symbol"] == symbol, "return_1d"]
    sizes = moves.abs()
    year = sizes.tail(365)
    low_limit = year.quantile(1/3)
    size = sizes.tail(7).mean()
    if size < low_limit:
        return MoveSize(size, "low")
    high_limit = year.quantile(2/3)
    if size > high_limit:
        return MoveSize(size, "high")
    return MoveSize(size, "mid")





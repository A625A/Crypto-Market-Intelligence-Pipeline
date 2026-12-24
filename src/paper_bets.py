"""Test on past days whether betting less after a "high" label is worth it.

What matters most: a fair comparison. Betting less always loses less in a bad
market, with or without good labels. So the labels also have to beat a plain
smaller bet that puts the same money at risk on average.

A bet here means owning a coin for one day, so it wins when the price rises.
We have no working up-or-down forecast to follow. Fees are left out, and
nothing here places a real order.
"""

import logging

import pandas as pd

from src.direction_signal import HOLDOUT_START
from src.market import load_market
from src.move_size import predict_move_size

logger = logging.getLogger(__name__)
BET = 100  # Dollars on each coin, each day.
YEAR = 365  # The labels compare with a full past year.


def compare_bets(prices: pd.DataFrame) -> pd.DataFrame:
    """Return one row per way of betting, with dollar results over the past days.

    `prices` is the table from market.load_market(). Held-out days are dropped.
    """
    days = daily_guesses(prices[prices["open_time"] < HOLDOUT_START])
    if days.empty:
        raise ValueError("Need a full year of prices before the first bet.")
    return score_bets(days)


def score_bets(days: pd.DataFrame) -> pd.DataFrame:
    """Compare the ways of betting on rows from daily_guesses()."""
    half_on_high = days["label"].map({"low": BET, "mid": BET, "high": BET / 2})
    return pd.DataFrame({
        "Same bet": _result(days, BET),
        "Half on high days": _result(days, half_on_high),
        "Smaller bet": _result(days, half_on_high.mean()),
    }).T


def daily_guesses(prices: pd.DataFrame) -> pd.DataFrame:
    """Each coin's move on a day, beside what we would have guessed the evening before."""
    rows = []
    for symbol, coin in prices.groupby("symbol"):
        for i in range(YEAR, len(coin)):
            guess = predict_move_size(coin.iloc[:i], symbol)
            rows.append({
                "day": coin["open_time"].iloc[i],
                "label": guess.label,
                "size": guess.size,
                "size_before": abs(coin["return_1d"].iloc[i - 1]),
                "move": coin["return_1d"].iloc[i],
            })
    return pd.DataFrame(rows, columns=["day", "label", "size", "size_before", "move"])


def _result(days, bet):
    daily = (days["move"] * bet).groupby(days["day"]).sum()
    money = daily.cumsum()
    highest = money.cummax().clip(lower=0)  # We start at zero dollars won.
    return {
        "average_bet": pd.Series(bet, index=days.index).mean(),
        "total": daily.sum(),
        "worst_day": daily.min(),
        "best_day": daily.max(),
        "biggest_drop": (money - highest).min(),
        "daily_swing": daily.std(ddof=0),
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    _, market = load_market()
    logger.info(compare_bets(market).round(2).to_string())

"""Check whether 8 in 10 closes really land inside the price range.

What matters most: the exam years are tried once, with the pass rule saved
first. The plan and the result are in docs/evaluation/price-range.md.
"""

import logging

import pandas as pd

from src.extractors.binance_history import HISTORY_PATH
from src.price_range import CHANCE, MEMORY, WEEK, YEAR, daily_reach

logger = logging.getLogger(__name__)
PRACTICE = ("2019-01-01", "2022-12-31")
EXAM = ("2023-01-01", "2026-11-30")


def range_days(candles: pd.DataFrame, period: tuple[str, str]) -> pd.DataFrame:
    """Each coin's real move on a day, beside the ranges known the evening before."""
    coins = []
    for symbol, coin in candles.groupby("symbol"):
        moves = coin["close"].pct_change()
        sizes = moves.abs()
        evening = pd.DataFrame({
            "Our range": daily_reach(moves),
            "Same width": sizes.rolling(MEMORY).quantile(CHANCE),
            "calm": sizes.rolling(WEEK).mean() < sizes.rolling(YEAR).mean(),
        }).shift(1)
        coins.append(evening.assign(symbol=symbol, day=coin["open_time"], size=sizes))
    days = pd.concat(coins, ignore_index=True).dropna()
    start, end = (pd.Timestamp(day, tz="UTC") for day in period)
    return days[days["day"].between(start, end)].astype({"calm": bool})


def score_ranges(days: pd.DataFrame) -> pd.DataFrame:
    """How often closes landed inside each range, and its interval score."""
    rows = {}
    for name in ["Our range", "Same width"]:
        inside = days["size"] <= days[name]
        rows[name] = {
            "inside": inside.mean(),
            "inside_calm": inside[days["calm"]].mean(),
            "inside_wild": inside[~days["calm"]].mean(),
            "width": 2 * days[name].mean(),
            "score": interval_score(days, name).mean(),
        }
    return pd.DataFrame(rows).T


def interval_score(days: pd.DataFrame, name: str) -> pd.Series:
    """Width plus a penalty for the distance missed. Lower is better."""
    missed_by = (days["size"] - days[name]).clip(lower=0)
    return 2 * days[name] + 2 / (1 - CHANCE) * missed_by


def passes(scores: pd.DataFrame) -> bool:
    """The rule from the plan."""
    ours = scores.loc["Our range"]
    return bool(0.77 <= ours["inside"] <= 0.83
                and 0.75 <= ours["inside_calm"] <= 0.85
                and 0.75 <= ours["inside_wild"] <= 0.85
                and ours["score"] < scores.loc["Same width", "score"])


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    history = pd.read_parquet(HISTORY_PATH)
    for title, years in {"Practice": PRACTICE, "Exam": EXAM}.items():
        result = score_ranges(range_days(history, years))
        logger.info("%s\n%s\nPasses: %s\n", title, result.round(4).to_string(), passes(result))

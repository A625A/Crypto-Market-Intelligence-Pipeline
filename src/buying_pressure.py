"""Test whether buying pressure helps call if a coin goes up or down tomorrow.

What matters most: a fair comparison, year by year. The same model is scored on
the same days with and without the clue, and one lucky year can't pass it.

The plan and results are in docs/evaluation/buying-pressure.md.
"""

import logging

import pandas as pd

from src.extractors.binance_history import HISTORY_PATH
from src.longer_history import build_rows, forecast, improvement, logistic
from src.market import FEATURES


logger = logging.getLogger(__name__)
PERIOD = ("2019-01-01", "2026-11-29")
CLUE = ["buying_today", "buying_7d"]
WITHOUT, WITH, SIMPLE = "Without the clue", "With the clue", "Simple guess"
RECIPES = {WITHOUT: (logistic, FEATURES, None), WITH: (logistic, [*FEATURES, *CLUE], None)}


def buying_pressure(candles: pd.DataFrame) -> pd.DataFrame:
    """Hurried buyers' share of volume, today and this week, against the 30 days before."""
    coins = []
    for _, coin in candles.sort_values("open_time").groupby("symbol"):
        today = _share(coin, 1)
        week = _share(coin, 7)
        month = _share(coin, 30)
        coins.append(coin[["symbol", "open_time"]].assign(
            buying_today=today - month.shift(1),
            buying_7d=week - month.shift(7),
        ))
    return pd.concat(coins)


def _share(coin, days):
    bought = coin["taker_buy_base_asset_volume"].rolling(days).sum()
    return bought / coin["volume"].rolling(days).sum()


def compare(candles: pd.DataFrame, period=PERIOD) -> pd.DataFrame:
    """Forecasts with and without the clue for every coin and day of the period."""
    rows = build_rows(candles).merge(
        buying_pressure(candles).dropna(), on=["symbol", "open_time"], validate="one_to_one")
    return forecast(rows, period, RECIPES)


def score(result: pd.DataFrame) -> pd.DataFrame:
    """Brier score and share of days called right, for each year and overall."""
    def summary(days):
        up = days["up"]
        row = {"coin_days": len(days)}
        for name in (SIMPLE, WITHOUT, WITH):
            row[f"{name}: brier"] = ((days[name] - up) ** 2).mean()
            row[f"{name}: right"] = ((days[name] > 0.5) == up).mean()
        # The better of always "up" and always "not up", picked with hindsight.
        row[f"{SIMPLE}: right"] = max(up.mean(), 1 - up.mean())
        return pd.Series(row)

    years = {str(year): summary(days) for year, days in result.groupby(result["open_time"].dt.year)}
    return pd.DataFrame({**years, "All": summary(result)}).T


def check_rules(result: pd.DataFrame) -> dict:
    """The four rules from the plan. The clue passes only if all are true."""
    scores = score(result)
    years, overall = scores.drop(index="All"), scores.loc["All"]
    better_years = (years[f"{WITH}: brier"] < years[f"{WITHOUT}: brier"]).sum()
    return {
        "beats the model without it": improvement(result, WITH, over=WITHOUT)[0] > 0,
        "beats the simple guess": improvement(result, WITH, over=SIMPLE)[0] > 0,
        "better in at least 6 years": bool(better_years >= 6),
        "more days right": bool(overall[f"{WITH}: right"] > overall[f"{SIMPLE}: right"]),
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    forecasts = compare(pd.read_parquet(HISTORY_PATH))
    logger.info(score(forecasts).round(4).T.to_string())
    for other in (WITHOUT, SIMPLE):
        logger.info("Brier improvement over %s, 95%% range: %.4f to %.4f",
                    other.lower(), *improvement(forecasts, WITH, over=other))
    logger.info(check_rules(forecasts))

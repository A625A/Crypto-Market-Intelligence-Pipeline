import numpy as np
import pandas as pd
import pytest

from src.buying_pressure import WITH, WITHOUT, buying_pressure, check_rules, compare, score


def candles(days, shares, close=None):
    close = np.full(days, 100.0) if close is None else close
    return pd.DataFrame({
        "symbol": "A", "open_time": pd.date_range("2018-01-01", periods=days, tz="UTC"),
        "open": close, "high": close * 1.01, "low": close * 0.99, "close": close,
        "volume": 10.0 + np.arange(days) % 3, "quote_asset_volume": 1.0, "number_of_trades": 1,
    }).assign(taker_buy_base_asset_volume=lambda frame: frame["volume"] * shares)


def test_the_clue_compares_with_the_30_days_before():
    shares = np.full(45, 0.5)
    shares[40:] = 0.6
    clue = buying_pressure(candles(45, shares))
    assert clue["buying_today"].iloc[40] == pytest.approx(0.1)
    assert clue["buying_7d"].iloc[39] == pytest.approx(0)
    assert 0 < clue["buying_7d"].iloc[40] < 0.1
    assert clue["buying_today"].iloc[:30].isna().all()


def test_the_clue_never_uses_later_days():
    shares = np.random.default_rng(1).uniform(0.4, 0.6, 80)
    whole = buying_pressure(candles(80, shares))
    pd.testing.assert_frame_equal(whole.iloc[:60], buying_pressure(candles(60, shares[:60])))


def test_a_real_clue_passes_and_noise_does_not():
    rng = np.random.default_rng(2)
    days = 365 * 8
    shares = rng.uniform(0.4, 0.6, days)
    # Tomorrow's move follows today's buying, plus noise.
    moves = np.r_[0, 0.2 * (shares[:-1] - 0.5)] + rng.normal(0, 0.01, days)
    close = 100 * np.exp(moves.cumsum())
    period = ("2019-01-01", "2025-12-28")
    assert all(check_rules(compare(candles(days, shares, close), period)).values())
    unrelated = compare(candles(days, rng.uniform(0.4, 0.6, days), close), period)
    assert not all(check_rules(unrelated).values())


def test_each_year_is_scored_on_its_own():
    result = pd.DataFrame({
        "open_time": pd.to_datetime(["2019-05-01", "2020-05-01", "2020-05-02"], utc=True),
        "up": [True, False, False], "Simple guess": 0.5, WITHOUT: 0.5, WITH: [0.9, 0.9, 0.1]})
    scores = score(result)
    assert list(scores.index) == ["2019", "2020", "All"]
    assert scores.loc["2019", f"{WITH}: brier"] == pytest.approx(0.01)
    assert scores.loc["2020", f"{WITH}: right"] == 0.5
    assert scores.loc["All", "Simple guess: right"] == pytest.approx(2 / 3)

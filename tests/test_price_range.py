import numpy as np
import pandas as pd
import pytest

from src.move_size import predict_move_size
from src.price_range import WEEK, daily_reach, predict_price_range
from src.range_exam import interval_score, passes, range_days, score_ranges


def prices(moves, symbol="BTCUSDT"):
    moves = np.asarray(moves, dtype=float)
    days = pd.date_range(end="2022-12-01", periods=len(moves), tz="UTC")
    return pd.DataFrame({"symbol": symbol, "open_time": days, "return_1d": moves, "close": 100 * np.cumprod(1 + moves)})


def random_moves(days, seed=1):
    return np.random.default_rng(seed).normal(0, 0.03, days)


def test_range_sits_evenly_around_the_last_close():
    table = prices(random_moves(706))
    result = predict_price_range(table, "BTCUSDT")
    close = table["close"].iloc[-1]
    assert result.low < close < result.high
    assert result.high - close == pytest.approx(close - result.low)
    assert result.chance == 0.8


def test_a_wild_week_widens_the_range():
    calm = random_moves(706)
    wild = calm.copy()
    wild[-7:] = [0.09, -0.09] * 3 + [0.09]
    assert daily_reach(pd.Series(wild)).iloc[-1] > 1.3 * daily_reach(pd.Series(calm)).iloc[-1]


def test_each_coin_uses_only_its_own_days():
    table = pd.concat([prices(random_moves(706)), prices(random_moves(706, seed=2) * 3, "SOLUSDT")])
    alone = predict_price_range(prices(random_moves(706)), "BTCUSDT")
    assert predict_price_range(table, "BTCUSDT") == alone


def test_no_range_without_enough_days():
    assert predict_price_range(prices(random_moves(400)), "BTCUSDT") is None


def test_week_matches_the_move_size_on_the_dashboard():
    table = prices(random_moves(706))
    week = table["return_1d"].abs().tail(WEEK).mean()
    assert week == pytest.approx(predict_move_size(table, "BTCUSDT").size)


def test_8_in_10_random_days_land_inside():
    days = range_days(prices(random_moves(4000)), ("2010-01-01", "2022-12-31"))
    assert score_ranges(days).loc["Our range", "inside"] == pytest.approx(0.8, abs=0.02)


def test_a_day_never_shapes_its_own_range():
    moves = random_moves(800)
    crash = moves.copy()
    crash[-1] = -0.9
    before, after = (range_days(prices(m), ("2010-01-01", "2022-12-31")).iloc[-1] for m in (moves, crash))
    assert after["Our range"] == before["Our range"]
    assert after["size"] == pytest.approx(0.9)


def test_interval_score_charges_ten_times_the_miss():
    days = pd.DataFrame({"size": [0.01, 0.05], "Our range": [0.03, 0.03]})
    assert interval_score(days, "Our range").tolist() == pytest.approx([0.06, 0.06 + 0.2])


def test_pass_needs_calm_and_wild_days_too():
    good = {"inside": 0.8, "inside_calm": 0.8, "inside_wild": 0.8, "score": 1.0}
    flat = {**good, "score": 1.1}
    assert passes(pd.DataFrame({"Our range": good, "Same width": flat}).T)
    assert not passes(pd.DataFrame({"Our range": {**good, "inside_wild": 0.7}, "Same width": flat}).T)
    assert not passes(pd.DataFrame({"Our range": {**good, "score": 1.2}, "Same width": flat}).T)

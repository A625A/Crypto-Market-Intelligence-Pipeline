import numpy as np
import pandas as pd
import pytest

from src.direction_signal import HOLDOUT_START
from src.paper_bets import compare_bets

CALM_YEAR = [0.01, -0.01] * 182 + [0.01]


def prices(moves, end=HOLDOUT_START - pd.Timedelta(days=1), symbol="BTCUSDT"):
    days = pd.date_range(end=end, periods=len(moves))
    return pd.DataFrame({"symbol": symbol, "open_time": days, "return_1d": moves})


def test_same_bet_puts_100_dollars_on_every_day():
    result = compare_bets(prices([*CALM_YEAR, 0.02, -0.03]))
    same = result.loc["Same bet"]
    assert same.average_bet == 100
    assert same.total == pytest.approx(-1)
    assert same.worst_day == pytest.approx(-3)


def test_bet_is_halved_only_after_a_high_label():
    # The first 10% drop comes as a surprise. It makes the next label high.
    result = compare_bets(prices([*CALM_YEAR, -0.10, -0.10]))
    assert result.loc["Half on high days", "total"] == pytest.approx(-10 - 5)
    assert result.loc["Half on high days", "average_bet"] == 75


def test_smaller_bet_risks_the_same_average_without_using_the_labels():
    result = compare_bets(prices([*CALM_YEAR, -0.10, -0.20]))
    assert result.loc["Smaller bet", "average_bet"] == 75
    assert result.loc["Smaller bet", "total"] == pytest.approx(-7.5 - 15)


def test_biggest_drop_is_measured_from_the_highest_point_so_far():
    result = compare_bets(prices([*CALM_YEAR, 0.05, -0.02, -0.02, 0.03]))
    assert result.loc["Same bet", "biggest_drop"] == pytest.approx(-4)


def test_coins_are_added_up_per_day():
    table = pd.concat([prices([*CALM_YEAR, -0.03]), prices([*CALM_YEAR, 0.01], symbol="ETHUSDT")])
    assert compare_bets(table).loc["Same bet", "worst_day"] == pytest.approx(-2)


def test_held_out_days_are_never_used():
    known = [*CALM_YEAR, 0.02, -0.03]
    later = prices([*known, 0.5, -0.5], end=HOLDOUT_START + pd.Timedelta(days=1))
    pd.testing.assert_frame_equal(compare_bets(later), compare_bets(prices(known)))


def test_needs_a_full_year_first():
    with pytest.raises(ValueError, match="full year"):
        compare_bets(prices(CALM_YEAR))

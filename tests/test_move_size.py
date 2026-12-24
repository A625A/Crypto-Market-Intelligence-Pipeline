import numpy as np
import pandas as pd
import pytest

from src.move_size import predict_move_size

# A calm-to-wild year of moves, evenly spread from 0.1% to 6%.
YEAR = np.linspace(0.001, 0.06, 358)


def prices(symbol, moves):
    """Rows like market.load_market() returns. Every second day is a fall."""
    moves = np.asarray(moves, dtype=float)
    signs = np.where(np.arange(len(moves)) % 2, -1, 1)
    days = pd.date_range(end="2026-01-01", periods=len(moves), tz="UTC")
    return pd.DataFrame({"symbol": symbol, "open_time": days, "return_1d": moves * signs})


def test_size_is_the_average_of_the_last_7_moves_ignoring_direction():
    last_week = [0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07]
    table = prices("BTCUSDT", [*YEAR, *last_week])
    assert predict_move_size(table, "BTCUSDT").size == pytest.approx(0.04)


@pytest.mark.parametrize("move, label", [(0.005, "low"), (0.03, "mid"), (0.055, "high")])
def test_label_compares_the_size_with_the_past_year(move, label):
    table = prices("BTCUSDT", [*YEAR, *[move] * 7])
    assert predict_move_size(table, "BTCUSDT").label == label


def test_each_coin_is_judged_only_against_itself():
    calm = prices("BTCUSDT", [*YEAR / 2, *[0.028] * 7])
    wild = prices("SOLUSDT", [*YEAR * 2, *[0.03] * 7])
    table = pd.concat([calm, wild], ignore_index=True)
    bitcoin, solana = (predict_move_size(table, s) for s in ["BTCUSDT", "SOLUSDT"])
    assert (bitcoin.size, bitcoin.label) == (pytest.approx(0.028), "high")
    assert (solana.size, solana.label) == (pytest.approx(0.03), "low")


def test_days_older_than_a_year_do_not_change_the_label():
    long_ago = [0.5] * 300
    table = prices("BTCUSDT", [*long_ago, *YEAR, *[0.055] * 7])
    assert predict_move_size(table, "BTCUSDT").label == "high"

import numpy as np
import pandas as pd
import pytest

from src.direction_signal import HOLDOUT_START
from src.move_size import predict_move_size
from src.move_size_clues import _line_up, fear_clues, score_clues

DATES = pd.date_range(end="2026-09-16", periods=500, tz="UTC")


def market(sizes, dates=DATES):
    """Two coins whose moves have the given sizes, up one day and down the next."""
    signs = np.where(np.arange(len(dates)) % 2, -1, 1)
    coins = []
    for symbol, scale in [("BTCUSDT", 1.0), ("SOLUSDT", 1.5)]:
        close = 100 * np.cumprod(1 + sizes * signs * scale)
        coins.append(pd.DataFrame({"symbol": symbol, "open_time": dates, "close": close,
                                   "return_1d": pd.Series(close).pct_change()}))
    return pd.concat(coins, ignore_index=True)


def random_sizes(count=len(DATES)):
    return np.random.default_rng(1).uniform(0.001, 0.06, count)


def test_clues_that_know_the_next_size_help():
    sizes = random_sizes()
    clues = pd.DataFrame({"date": DATES, "clue": np.append(sizes[1:], np.nan)})
    score = score_clues(market(sizes), clues)
    assert score.helps
    assert score.miss_clues < min(score.miss_average, score.miss_model) / 2


def test_beating_the_plain_average_is_not_enough():
    # Calm and wild weeks take turns, so the plain average is wrong at every turn.
    # A model learns that without any clue.
    sizes = np.resize([0.005] * 7 + [0.05] * 7, len(DATES)) + random_sizes() / 50
    noise = pd.DataFrame({"date": DATES, "clue": np.random.default_rng(2).normal(size=len(DATES))})
    score = score_clues(market(sizes), noise)
    assert score.gain_over_average[0] > 0
    assert not score.helps


def test_held_out_days_never_change_the_score():
    dates = pd.date_range(end="2026-12-01", periods=600, tz="UTC")
    sizes, wild = random_sizes(600), random_sizes(600)
    wild[dates >= HOLDOUT_START] = 0.3
    clues = pd.DataFrame({"date": dates, "clue": np.arange(600.0)})
    assert score_clues(market(sizes, dates), clues) == score_clues(market(wild, dates), clues)


def test_the_7_day_average_is_the_one_on_the_dashboard():
    prices = market(random_sizes())
    rows = _line_up(prices, pd.DataFrame({"date": DATES, "clue": 1.0}))
    last = rows[rows["symbol"] == "SOLUSDT"].iloc[-1]
    assert last["week"] == pytest.approx(predict_move_size(prices, "SOLUSDT").size)


def test_too_few_days_are_refused():
    clues = pd.DataFrame({"date": DATES[-100:], "clue": 1.0})
    with pytest.raises(ValueError, match="Need more than"):
        score_clues(market(random_sizes()), clues)


def test_fear_clues_join_both_files_by_date(tmp_path):
    pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-01-02"]), "vix_close": [15.0, 20.0]}
                 ).to_parquet(tmp_path / "macro.parquet")
    pd.DataFrame({"fear_greed_value": [40, 60], "date": ["2026-01-02", "2026-01-03"]}
                 ).to_csv(tmp_path / "mood.csv", index=False)
    clues = fear_clues(tmp_path / "macro.parquet", tmp_path / "mood.csv")
    assert clues[["vix_close", "fear_greed_value"]].to_numpy().tolist() == [[20.0, 40.0]]

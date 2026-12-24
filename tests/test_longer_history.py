import numpy as np
import pandas as pd
import pytest

from src import longer_history
from src.longer_history import RECIPES, TRENDS, build_rows, pick_winner, score_recipes

PERIOD = ("2020-01-01", "2020-06-30")


@pytest.fixture
def rows():
    days = pd.date_range("2018-06-01", "2020-06-30", tz="UTC")
    frame = pd.MultiIndex.from_product([days, ["A", "B"]], names=["open_time", "symbol"]).to_frame(index=False)
    rng = np.random.default_rng(1)
    frame[TRENDS] = rng.normal(size=(len(frame), len(TRENDS)))
    frame["up"] = rng.random(len(frame)) < 0.5
    return frame


def test_a_real_pattern_beats_the_simple_guess(rows):
    rows["up"] = rows["return_1d"] + np.random.default_rng(2).normal(size=len(rows)) > 0
    scores = score_recipes(rows, PERIOD, RECIPES)
    assert (scores.loc[list(RECIPES), "low"] > 0).all()
    assert pick_winner(scores) in RECIPES


def test_random_days_do_not_pass(rows):
    scores = score_recipes(rows, PERIOD, RECIPES)
    assert not any(longer_history.passes_exam(scores, name) for name in RECIPES)


def test_no_winner_when_the_simple_guess_is_best():
    scores = pd.DataFrame({"brier": {"Simple guess": 0.249, "All years": 0.251}})
    assert pick_winner(scores) is None


def test_recipes_only_learn_from_earlier_days(rows, monkeypatch):
    seen = []

    class Spy:
        def fit(self, inputs, up):
            seen.append(rows.loc[inputs.index, "open_time"])
            return self

        def predict_proba(self, inputs):
            assert rows.loc[inputs.index, "open_time"].min() > seen[-1].max()
            return np.full((len(inputs), 2), 0.5)

    monkeypatch.setitem(longer_history.RECIPES, "Spy", (Spy, TRENDS, 100))
    scores = score_recipes(rows, PERIOD, ["Spy"])
    assert all(days.nunique() == 100 for days in seen)
    assert scores.loc["Spy", "coin_days"] == 182 * 2  # Every day of the period, once.


def test_inputs_never_use_later_prices():
    days = pd.date_range("2020-01-01", periods=130, tz="UTC")
    rng = np.random.default_rng(3)
    close = 100 * np.exp(rng.normal(0, 0.02, 130).cumsum())
    candles = pd.DataFrame({
        "symbol": "A", "open_time": days, "open": close, "high": close * 1.01, "low": close * 0.99,
        "close": close, "volume": rng.uniform(1, 2, 130), "quote_asset_volume": 1.0,
        "number_of_trades": 1})
    whole = build_rows(candles)
    cut = build_rows(candles.iloc[:110])
    pd.testing.assert_frame_equal(whole.iloc[:len(cut)], cut)
    assert whole["open_time"].min() == days[90]
    assert whole["up"].iloc[0] == (close[91] > close[90])

import numpy as np
import pandas as pd
import pytest

from src import direction_signal
from src.direction_signal import HOLDOUT_START, news_signal, score_signal
from src.market import FEATURES, SYMBOLS


@pytest.fixture
def prices():
    """400 random days per coin, ending the day before the holdout."""
    dates = pd.date_range(end=HOLDOUT_START - pd.Timedelta(days=1), periods=400)
    panel = pd.MultiIndex.from_product([dates, SYMBOLS], names=["open_time", "symbol"])
    frame = panel.to_frame(index=False)
    rng = np.random.default_rng(3)
    returns = rng.normal(0, 0.03, (len(dates), len(SYMBOLS)))
    frame["close"] = (100 * np.exp(returns.cumsum(axis=0))).ravel()
    frame[FEATURES] = rng.normal(size=(len(frame), len(FEATURES)))
    return frame


def signal_from(prices, values):
    return prices[["symbol", "open_time"]].rename(columns={"open_time": "date"}).assign(clue=values)


def tomorrow_goes_up(prices):
    return (prices.groupby("symbol")["close"].shift(-1) > prices["close"]).astype(float)


def test_a_real_clue_helps(prices):
    noise = np.random.default_rng(4).normal(0, 1, len(prices))
    result = score_signal(prices, signal_from(prices, tomorrow_goes_up(prices) + noise))
    assert result.helps
    assert result.low > 0
    assert result.brier_with < result.brier_without


def test_random_numbers_do_not_help(prices):
    noise = np.random.default_rng(5).normal(size=len(prices))
    assert not score_signal(prices, signal_from(prices, noise)).helps


def test_beating_a_bad_model_is_not_enough(prices, monkeypatch):
    # The clue improves the forecast every day, but saying 50% is still better.
    def mostly_wrong(train, test, columns):
        chance_of_the_truth = 0.2 if "clue" in columns else 0.1
        up = test["target_return_next_1d"] > 0
        return np.where(up, chance_of_the_truth, 1 - chance_of_the_truth)

    monkeypatch.setattr(direction_signal, "_chances", mostly_wrong)
    result = score_signal(prices, signal_from(prices, 1.0))
    assert result.low > 0
    assert not result.helps


def test_held_out_days_change_nothing(prices):
    later = prices.tail(3 * 30).copy()
    later["open_time"] += pd.Timedelta(days=30)
    later["close"] *= 5
    longer = pd.concat([prices, later], ignore_index=True)
    clue = np.random.default_rng(6).normal(size=len(longer))
    assert score_signal(longer, signal_from(longer, clue)) == score_signal(
        prices, signal_from(prices, clue[:len(prices)]))


def test_training_stops_before_the_days_it_is_asked_about(prices, monkeypatch):
    original = direction_signal._chances
    tested = []

    def check(train, test, columns):
        assert train["open_time"].max() < test["open_time"].min()
        tested.extend(test["open_time"])
        return original(train, test, columns)

    monkeypatch.setattr(direction_signal, "_chances", check)
    result = score_signal(prices, signal_from(prices, 1.0))
    # 400 days, minus one without a known next day, minus 270 for training.
    assert result.days == 129
    assert max(tested) < HOLDOUT_START - pd.Timedelta(days=1)


def test_one_value_per_day_is_shared_by_all_coins(prices):
    days = prices["open_time"].unique()
    clue = np.random.default_rng(7).normal(size=len(days))
    shared = pd.DataFrame({"date": days, "clue": clue})
    per_coin = signal_from(prices, np.repeat(clue, len(SYMBOLS)))
    assert score_signal(prices, shared) == score_signal(prices, per_coin)


def test_too_little_history_is_refused(prices):
    short = signal_from(prices, 1.0).tail(3 * 200)
    with pytest.raises(ValueError, match="199 days"):
        score_signal(prices, short)


def test_news_is_compared_with_the_week_before(tmp_path):
    days = pd.date_range("2026-01-01", periods=9)
    news = pd.DataFrame({"date": days, "articles": 100, "crypto_articles": [10] * 7 + [20, 10],
                         "crypto_tone": [1.0] * 7 + [3.0, 1.0]})
    path = tmp_path / "news.csv"
    news.to_csv(path, index=False)
    signal = news_signal(path).set_index("date")
    assert signal.loc["2026-01-08", "news_tone_change"] == pytest.approx(2.0)
    assert signal.loc["2026-01-08", "news_share_change"] == pytest.approx(1.0)
    assert signal.loc["2026-01-03"].isna().all()  # Too little to compare with.

    # A later day never changes an earlier row.
    news.iloc[:8].to_csv(path, index=False)
    pd.testing.assert_frame_equal(news_signal(path).set_index("date"), signal.iloc[:8], check_freq=False)

    # A missing day stays empty and is not replaced by its neighbor.
    news.drop(index=6).to_csv(path, index=False)
    gap = news_signal(path).set_index("date")
    assert gap.loc["2026-01-07"].isna().all()
    assert gap.loc["2026-01-08", "news_tone_change"] == pytest.approx(2.0)

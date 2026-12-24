import json

import numpy as np
import pandas as pd
import pytest

from src import forecasting as model
from src.market import FEATURES, SYMBOLS


@pytest.fixture
def gold():
    dates = pd.date_range("2023-01-01", periods=706, tz="UTC")
    panel = pd.MultiIndex.from_product([dates, SYMBOLS], names=["open_time", "symbol"])
    frame = panel.to_frame(index=False)
    rng = np.random.default_rng(13)
    frame["close"] = rng.normal(100, 5, len(frame))
    frame[FEATURES] = rng.normal(size=(len(frame), len(FEATURES)))
    return frame


def test_targets_skip_gaps_and_keep_last_predictors(gold):
    sample = gold.iloc[:9].drop(index=3).iloc[::-1]
    labeled = model.add_targets(sample)
    assert pd.isna(labeled.iloc[-1].target_close_next_1d)
    assert labeled.iloc[-2].target_close_next_1d == gold.loc[4, "close"]
    assert labeled.iloc[:3].target_return_next_1d.isna().all()
    assert labeled.iloc[:3][FEATURES].notna().all().all()


def test_dates_stay_together_and_scaling_sees_only_training_data(gold, monkeypatch):
    fit_dates = []
    original = model.StandardScaler.fit

    def record_fit(self, X, y=None):
        assert list(X.columns) == FEATURES
        fit_dates.append(gold.loc[X.index, "open_time"])
        return original(self, X, y)

    monkeypatch.setattr(model.StandardScaler, "fit", record_fit)
    predictions, report = model.run_experiment(gold)
    assert [len(d) for d in fit_dates] == [3 * n for n in (615, 645, 675, 705) for _ in range(2)]
    for dates in fit_dates:
        assert dates.value_counts().eq(3).all()
        assert dates.max() == gold.open_time.min() + pd.Timedelta(days=len(dates) // 3 - 1)
    assert {p["symbol"] for p in predictions} == set(SYMBOLS)
    assert all(0 <= p["probability_up"] <= 1 for p in predictions)
    assert report["training_count"] == 2115
    assert all(row["n"] == 270 for row in report["metrics"])
    json.dumps([predictions, report], allow_nan=False)


def test_benchmarks_use_identical_observations(gold):
    _, report = model.run_experiment(gold)
    metrics = {row["model"]: row for row in report["metrics"]}
    closes = gold.close.to_numpy().reshape(-1, 3)
    returns = (closes[1:] / closes[:-1] - 1)[-90:]
    assert metrics["50% probability"]["accuracy"] == pytest.approx((returns <= 0).mean())
    assert metrics["50% probability"]["brier"] == 0.25
    assert metrics["50% probability"]["log_loss"] == pytest.approx(np.log(2))
    assert metrics["Zero return"]["mae"] == pytest.approx(np.abs(returns).mean())
    assert metrics["Zero return"]["rmse"] == pytest.approx(np.sqrt((returns ** 2).mean()))
    y = closes[1:] > closes[:-1]
    freq = np.repeat([y[:days].mean() for days in (615, 645, 675)], 30)
    assert metrics["Historical frequency"]["brier"] == pytest.approx(
        ((freq[:, None] - y[-90:]) ** 2).mean()
    )


def test_future_changes_cannot_affect_earlier_predictions(gold):
    before, _ = model.walk_forward(model.add_targets(gold).dropna())
    change_date = gold.open_time.max() - pd.Timedelta(days=29)
    gold.loc[gold.open_time >= change_date, ["close", *FEATURES]] *= 5
    after, _ = model.walk_forward(model.add_targets(gold).dropna())
    earlier = before.open_time < change_date
    columns = ["symbol", "open_time", "probability_up", "expected_return", "frequency"]
    pd.testing.assert_frame_equal(before.loc[earlier, columns], after.loc[earlier, columns])
    assert not before.loc[~earlier, columns].equals(after.loc[~earlier, columns])


def test_incomplete_panel_rejected(gold):
    with pytest.raises(ValueError, match="panel"):
        model.run_experiment(gold.iloc[:-1])

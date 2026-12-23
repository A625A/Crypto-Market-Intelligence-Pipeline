import numpy as np
import pandas as pd
import pytest

from src.models import baseline

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]


@pytest.fixture
def dataset():
    """450 days per asset: 10 warm-up rows, then features, then one unlabeled day."""
    dates = pd.date_range("2024-01-01", periods=450)
    frame = pd.MultiIndex.from_product([SYMBOLS, dates], names=["symbol", "date"]).to_frame(index=False)
    rng = np.random.default_rng(7)
    for column in baseline.FEATURES:
        frame[column] = rng.normal(size=len(frame))
    frame["has_candle_features"] = ~frame["date"].isin(dates[:10])
    frame[baseline.TARGET] = rng.normal(0, 0.03, len(frame))
    frame.loc[frame["date"] == dates[-1], baseline.TARGET] = np.nan
    return frame


def test_features_exclude_targets_and_audit_columns():
    assert not [f for f in baseline.FEATURES if f.startswith(("target_", "has_"))]
    assert len(set(baseline.FEATURES)) == len(baseline.FEATURES)


def test_unlabeled_and_warmup_rows_are_not_used(dataset):
    rows = baseline.select_labeled_rows(dataset)
    assert rows[baseline.TARGET].notna().all()
    assert rows["date"].min() == pd.Timestamp("2024-01-11")
    assert rows["date"].max() == dataset["date"].max() - pd.Timedelta(days=1)


def test_missing_asset_or_feature_is_rejected(dataset):
    with pytest.raises(ValueError, match="SOLUSDT"):
        baseline.select_labeled_rows(dataset[dataset["symbol"] != "SOLUSDT"])
    with pytest.raises(ValueError, match="return_1d"):
        baseline.select_labeled_rows(dataset.drop(columns="return_1d"))


def test_folds_never_train_on_labels_from_the_test_period(dataset):
    rows = baseline.select_labeled_rows(dataset)
    folds = baseline.make_folds(rows["date"])

    tested = []
    for train_dates, test_dates in folds:
        # The label of day t is realized at t + 1.
        assert train_dates.max() + pd.Timedelta(days=1) < test_dates.min()
        assert len(test_dates) <= baseline.TEST_DAYS
        tested.extend(test_dates)
    all_dates = sorted(rows["date"].unique())
    assert tested == all_dates[baseline.MIN_TRAIN_DAYS:]


def test_too_little_history_is_an_error():
    dates = pd.Series(pd.date_range("2024-01-01", periods=baseline.MIN_TRAIN_DAYS))
    with pytest.raises(ValueError, match="history"):
        baseline.make_folds(dates)


def test_future_changes_cannot_affect_earlier_predictions(dataset):
    rows = baseline.select_labeled_rows(dataset)
    before = baseline.walk_forward(rows)
    change = baseline.make_folds(rows["date"])[1][1].min()
    changed = rows.copy()
    changed.loc[changed["date"] >= change, [*baseline.FEATURES, baseline.TARGET]] *= 50
    after = baseline.walk_forward(changed)

    earlier = before["date"] < change
    assert earlier.any() and not earlier.all()
    pd.testing.assert_frame_equal(before[earlier], after[earlier])
    assert not before.loc[~earlier, "ridge"].equals(after.loc[~earlier, "ridge"])


def test_naive_forecasts_use_only_past_returns(dataset):
    rows = baseline.select_labeled_rows(dataset)
    predictions = baseline.walk_forward(rows)
    assert predictions["zero"].eq(0).all()

    train_dates, test_dates = baseline.make_folds(rows["date"])[0]
    btc = rows[rows["symbol"] == "BTCUSDT"]
    expected = btc.loc[btc["date"].isin(train_dates), baseline.TARGET].mean()
    first = predictions[(predictions["symbol"] == "BTCUSDT") & predictions["date"].isin(test_dates)]
    np.testing.assert_allclose(first["historical_mean"], expected)
    merged = predictions.merge(rows[["symbol", "date", "return_1d"]], on=["symbol", "date"])
    np.testing.assert_allclose(merged["persistence"], merged["return_1d"])


def test_features_missing_for_a_whole_training_window_are_tolerated(dataset):
    early = dataset["date"] < "2025-01-20"
    dataset.loc[early, "market_cap_change_1d"] = np.nan
    predictions = baseline.walk_forward(baseline.select_labeled_rows(dataset))
    assert np.isfinite(predictions["ridge"]).all()


def test_one_corrupt_input_cannot_produce_an_extreme_forecast(dataset):
    # CoinGecko once reported BTC volume about 60 times too low for a day.
    rows = baseline.select_labeled_rows(dataset)
    corrupt = rows["date"].max()
    rows.loc[rows["date"] == corrupt, "total_volume_change_1d"] = 1000.0
    predictions = baseline.walk_forward(rows)
    assert predictions.loc[predictions["date"] == corrupt, "ridge"].abs().max() < 0.05


def test_ridge_beats_naive_forecasts_when_a_signal_exists(dataset):
    dataset[baseline.TARGET] = 0.02 * dataset["return_1d"].where(dataset[baseline.TARGET].notna())
    predictions = baseline.walk_forward(baseline.select_labeled_rows(dataset))
    comparison = baseline.compare_with_naive(predictions).set_index("naive")
    assert comparison["beats_naive"].all()


def test_scores_are_computed_per_asset_and_overall():
    predictions = pd.DataFrame({
        "symbol": ["BTCUSDT", "BTCUSDT", "ETHUSDT", "ETHUSDT"],
        "date": pd.to_datetime(["2025-01-01", "2025-01-02"] * 2),
        "actual": [0.02, -0.02, 0.01, 0.0],
        "ridge": [0.02, 0.02, 0.01, 0.0],
        "zero": 0.0, "historical_mean": 0.01, "persistence": -0.01,
    })
    scores = baseline.score_predictions(predictions).set_index(["symbol", "model"])
    btc = scores.loc[("BTCUSDT", "ridge")]
    assert btc["n"] == 2
    assert btc["mae"] == pytest.approx(0.02)
    assert btc["rmse"] == pytest.approx(np.sqrt(0.0008))
    assert btc["direction_accuracy"] == 0.5
    assert btc["r2_vs_zero"] == pytest.approx(1 - 0.0016 / 0.0008)
    # A zero forecast calls "non-up", which is right for the falling and flat days.
    assert scores.loc[("ALL", "zero"), "direction_accuracy"] == 0.5
    assert scores.loc[("ALL", "zero"), "r2_vs_zero"] == 0


def test_comparison_counts_days_not_correlated_asset_rows():
    dates = pd.to_datetime(["2025-01-01", "2025-01-02"])
    predictions = pd.DataFrame({
        "symbol": np.repeat(SYMBOLS, 2), "date": list(dates) * 3,
        "actual": 0.0, "ridge": [0.1, 0.3] * 3,
        "zero": 0.0, "historical_mean": 0.0, "persistence": 0.0,
    })
    row = baseline.compare_with_naive(predictions).set_index("naive").loc["zero"]
    # Daily squared-error improvements are -0.01 and -0.09.
    assert row["days"] == 2
    assert row["mse_improvement"] == pytest.approx(-0.05)
    assert row["t_stat"] == pytest.approx(-0.05 / 0.04)
    assert not row["beats_naive"]


def test_file_run_saves_predictions_and_metrics(dataset, tmp_path):
    source = tmp_path / "dataset.parquet"
    dataset.to_parquet(source, index=False)
    baseline.run_baseline(source, tmp_path / "out")
    predictions = pd.read_parquet(tmp_path / "out/predictions.parquet")
    assert not predictions.duplicated(["symbol", "date"]).any()
    assert set(pd.read_csv(tmp_path / "out/metrics.csv")["symbol"]) == {"ALL", *SYMBOLS}
    assert len(pd.read_csv(tmp_path / "out/comparison.csv")) == 3


def test_missing_dataset_names_the_command_to_run(tmp_path):
    with pytest.raises(FileNotFoundError, match="src.run_pipeline"):
        baseline.run_baseline(tmp_path / "missing.parquet", tmp_path)

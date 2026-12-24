import numpy as np
import pandas as pd

from src.features import candle_features
from src.features.candle_features import create_candle_features


def make_clean_ohlcv_rows(periods=80):
    dates = pd.date_range("2024-01-01", periods=periods, freq="D", tz="UTC")
    close = np.arange(periods, dtype=float) + 100.0

    return pd.DataFrame(
        {
            "symbol": " btcusdt ",
            "open_time": dates,
            "open": close - 0.5,
            "high": close + 1.0,
            "low": close - 2.0,
            "close": close,
            "volume": np.arange(periods, dtype=float) + 1000.0,
            "quote_asset_volume": np.arange(periods, dtype=float) + 100000.0,
            "number_of_trades": np.arange(periods, dtype=float) + 500.0,
        }
    )


def test_create_candle_features_retains_latest_predictors_without_labels(tmp_path):
    input_path = tmp_path / "binance_ohlcv_clean.csv"
    output_path = tmp_path / "candle_features.parquet"
    raw_df = make_clean_ohlcv_rows()

    raw_df.to_csv(input_path, index=False)

    features = create_candle_features(input_path, output_path)

    assert "symbol" in features.columns
    assert not features.filter(regex="^target_").columns.size
    assert features["symbol"].unique().tolist() == ["BTCUSDT"]
    assert len(features) == 8
    assert features["open_time"].max() == raw_df["open_time"].max()
    assert output_path.exists()

    saved = pd.read_parquet(output_path)
    assert len(saved) == len(features)


def test_create_candle_features_drops_infinite_change_features(tmp_path):
    input_path = tmp_path / "binance_ohlcv_clean.csv"
    output_path = tmp_path / "candle_features.parquet"
    raw_df = make_clean_ohlcv_rows()

    raw_df.loc[72, "volume"] = 0.0
    raw_df.loc[72, "quote_asset_volume"] = 0.0
    raw_df.loc[72, "number_of_trades"] = 0.0
    raw_df.to_csv(input_path, index=False)

    features = create_candle_features(input_path, output_path)
    numeric_features = features.select_dtypes(include="number")

    assert np.isfinite(numeric_features.to_numpy()).all()


def test_a_newly_added_feature_reaches_the_saved_file(monkeypatch, tmp_path):
    input_path = tmp_path / "binance_ohlcv_clean.csv"
    output_path = tmp_path / "candle_features.parquet"
    make_clean_ohlcv_rows().to_csv(input_path, index=False)
    original = candle_features.add_candle_features
    monkeypatch.setattr(
        candle_features,
        "add_candle_features",
        lambda group: original(group).assign(brand_new_feature=1.0),
    )

    create_candle_features(input_path, output_path)

    assert "brand_new_feature" in pd.read_parquet(output_path)

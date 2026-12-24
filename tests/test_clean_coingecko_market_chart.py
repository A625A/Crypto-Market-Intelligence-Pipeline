import json

import pandas as pd
import pytest

from src.transformers.clean_coingecko_market_chart import clean_coingecko_market_chart


def write_binance_closes(tmp_path, closes):
    """Write a minimal cleaned Binance file from (symbol, day, close) rows."""
    path = tmp_path / "binance_clean.csv"
    df = pd.DataFrame(closes, columns=["symbol", "open_time", "close"])
    df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
    df.to_csv(path, index=False)
    return path


def write_btc_raw(tmp_path, points):
    """Write raw BTC data from (timestamp, price) points."""
    path = tmp_path / "coingecko_raw.json"
    points = [(int(pd.Timestamp(t).timestamp() * 1000), p) for t, p in points]
    data = {
        "prices": points,
        "market_caps": [(t, p * 1000) for t, p in points],
        "total_volumes": [(t, p * 10) for t, p in points],
    }
    raw = {"BTCUSDT": {"coingecko_id": "bitcoin", "data": data}}
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path


def test_clean_coingecko_market_chart_normalizes_daily_market_data(tmp_path):
    raw_path = tmp_path / "coingecko_raw.json"
    output_path = tmp_path / "coingecko_clean.csv"

    raw_data = {
        "BTCUSDT": {
            "coingecko_id": "bitcoin",
            "data": {
                "prices": [
                    [1704067200000, "42000.5"],
                    [1704153600000, "43000.0"],
                ],
                "market_caps": [
                    [1704067200000, "820000000000"],
                    [1704153600000, "840000000000"],
                ],
                "total_volumes": [
                    [1704067200000, "25000000000"],
                    [1704153600000, "26000000000"],
                ],
            },
        },
        "ETHUSDT": {
            "coingecko_id": "ethereum",
            "data": {
                "prices": [[1704067200000, "2200.0"]],
                "market_caps": [[1704067200000, "265000000000"]],
                "total_volumes": [[1704067200000, "12000000000"]],
            },
        },
    }

    raw_path.write_text(json.dumps(raw_data), encoding="utf-8")

    binance_path = write_binance_closes(
        tmp_path,
        [
            ("BTCUSDT", "2023-12-31", 42000.0),
            ("BTCUSDT", "2024-01-01", 43000.0),
            ("ETHUSDT", "2023-12-31", 2200.0),
        ],
    )

    cleaned = clean_coingecko_market_chart(raw_path, output_path, binance_path)

    assert list(cleaned.columns) == [
        "symbol",
        "coingecko_id",
        "date",
        "coingecko_price_usd",
        "coingecko_market_cap_usd",
        "coingecko_total_volume_usd",
    ]
    assert len(cleaned) == 3
    assert cleaned["symbol"].tolist() == ["BTCUSDT", "BTCUSDT", "ETHUSDT"]
    assert cleaned["date"].astype(str).tolist() == [
        "2023-12-31",
        "2024-01-01",
        "2023-12-31",
    ]
    assert cleaned["coingecko_price_usd"].tolist() == [42000.5, 43000.0, 2200.0]
    assert output_path.exists()

    saved = pd.read_csv(output_path)
    assert len(saved) == 3


def test_midnight_today_is_yesterdays_close_and_live_point_is_dropped(tmp_path):
    today = pd.Timestamp.now(tz="UTC").normalize()
    yesterday = today - pd.Timedelta(days=1)
    raw_path = write_btc_raw(
        tmp_path,
        [
            (yesterday, 100.0),
            (today, 110.0),
            # CoinGecko ends the response with the live price at request time.
            (today + pd.Timedelta(seconds=1), 110.5),
        ],
    )
    binance_path = write_binance_closes(
        tmp_path,
        [
            ("BTCUSDT", yesterday - pd.Timedelta(days=1), 100.0),
            ("BTCUSDT", yesterday, 110.0),
        ],
    )

    cleaned = clean_coingecko_market_chart(
        raw_path, tmp_path / "clean.csv", binance_path
    )

    assert cleaned["date"].tolist() == [
        (yesterday - pd.Timedelta(days=1)).date(),
        yesterday.date(),
    ]
    assert cleaned["coingecko_price_usd"].tolist() == [100.0, 110.0]


def test_live_point_in_an_old_raw_file_is_not_used_as_a_daily_value(tmp_path):
    raw_path = write_btc_raw(
        tmp_path,
        [("2024-01-02T00:00:00Z", 100.0), ("2024-01-02T21:48:30Z", 100.4)],
    )
    binance_path = write_binance_closes(
        tmp_path,
        [("BTCUSDT", "2024-01-01", 100.0), ("BTCUSDT", "2024-01-02", 100.4)],
    )

    cleaned = clean_coingecko_market_chart(
        raw_path, tmp_path / "clean.csv", binance_path
    )

    assert cleaned["date"].astype(str).tolist() == ["2024-01-01"]
    assert cleaned["coingecko_price_usd"].tolist() == [100.0]


def test_snapshots_taken_late_or_without_a_binance_close_are_dropped(tmp_path):
    raw_path = write_btc_raw(
        tmp_path,
        [
            ("2024-01-02T00:00:00Z", 100.2),
            # Real case, 2026-02-22: the price had already moved into the next day.
            ("2024-01-03T00:00:00Z", 96.4),
            ("2024-01-04T00:00:00Z", 95.0),
        ],
    )
    binance_path = write_binance_closes(
        tmp_path,
        [("BTCUSDT", "2024-01-01", 100.0), ("BTCUSDT", "2024-01-02", 100.0)],
    )

    cleaned = clean_coingecko_market_chart(
        raw_path, tmp_path / "clean.csv", binance_path
    )

    assert cleaned["date"].astype(str).tolist() == ["2024-01-01"]


def test_missing_binance_file_fails(tmp_path):
    raw_path = write_btc_raw(tmp_path, [("2024-01-02T00:00:00Z", 100.0)])

    with pytest.raises(FileNotFoundError, match="Clean Binance file not found"):
        clean_coingecko_market_chart(
            raw_path, tmp_path / "clean.csv", tmp_path / "absent.csv"
        )


def test_clean_coingecko_market_chart_rejects_missing_metric(tmp_path):
    raw_path = tmp_path / "coingecko_raw.json"
    output_path = tmp_path / "coingecko_clean.csv"

    raw_data = {
        "BTCUSDT": {
            "coingecko_id": "bitcoin",
            "data": {
                "prices": [[1704067200000, 42000.5]],
                "market_caps": [[1704067200000, 820000000000]],
            },
        },
    }

    raw_path.write_text(json.dumps(raw_data), encoding="utf-8")

    binance_path = write_binance_closes(
        tmp_path, [("BTCUSDT", "2023-12-31", 42000.0)]
    )

    with pytest.raises(ValueError, match="Missing required CoinGecko metrics"):
        clean_coingecko_market_chart(raw_path, output_path, binance_path)

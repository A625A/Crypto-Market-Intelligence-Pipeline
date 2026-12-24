"""Only these tests manufacture Binance responses. No network or project files."""

import json

import pandas as pd
import pytest
import requests

from src import market

CUTOFF = pd.Timestamp("2026-04-01", tz="UTC")
NOW = CUTOFF + pd.Timedelta(hours=3)
DAY_MS = 86_400_000


@pytest.fixture
def clock():
    return {"now": NOW}


@pytest.fixture
def klines(monkeypatch, clock):
    rows = {}
    for offset, symbol in enumerate(market.SYMBOLS):
        rows[symbol] = []
        for day in range(730):
            start = CUTOFF.value // 10**6 - (730 - day) * DAY_MS
            price = 1000 + offset * 500 + day
            rows[symbol].append([
                start, str(price), str(price + 2), str(price - 2), str(price + 1),
                "100", start + DAY_MS - 1, "300000", 50, "30", "90000", "0",
            ])

    def get(url, params=None, timeout=None):
        if url.endswith("/time"):
            data = {"serverTime": clock["now"].value // 10**6}
        else:
            assert url.endswith("/klines")
            assert params["interval"] == "1d" and params["limit"] == 730
            assert params["endTime"] == clock["now"].normalize().value // 10**6 - 1
            data = rows[params["symbol"]]
            if data is None:
                raise requests.Timeout("offline")
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps(data, indent=1).encode()
        return response

    monkeypatch.setattr(market, "_now", lambda: clock["now"])
    monkeypatch.setattr(requests, "get", get)
    return rows


def test_snapshot_byte_preservation_and_frozen_replay(tmp_path, klines, monkeypatch):
    with pytest.raises(FileNotFoundError):
        market.load_market(tmp_path)

    meta, old = market.refresh(tmp_path)
    folder = tmp_path / "snapshots" / meta["snapshot_id"]
    raw = folder / "bronze" / "BTCUSDT.json"
    original = json.dumps(klines["BTCUSDT"], indent=1).encode()
    assert raw.read_bytes() == original
    assert pd.Timestamp(meta["cutoff"]) == CUTOFF
    assert pd.Timestamp(meta["refreshed_at"]) == NOW
    assert old.groupby("symbol").size().tolist() == [706] * 3
    assert old.open_time.max() == CUTOFF - pd.Timedelta(days=1)
    assert old.loc[705, "return_1d"] == pytest.approx(1730 / 1729 - 1)
    assert not old.isna().any().any()
    assert not any(name.startswith("target") for name in old)

    # A source correction must affect neither earlier rows nor other assets.
    klines["BTCUSDT"][-1][4] = "1728"
    newer, changed = market.refresh(tmp_path)
    assert newer["snapshot_id"] != meta["snapshot_id"]
    assert raw.read_bytes() == original
    pd.testing.assert_frame_equal(old.drop(705), changed.drop(705))
    assert old.loc[705, "close"] != changed.loc[705, "close"]

    monkeypatch.setattr(market, "_now", lambda: NOW + pd.Timedelta(days=180))
    pd.testing.assert_frame_equal(market.replay(meta["snapshot_id"], tmp_path), old)
    assert market.load_market(tmp_path)[0] == newer


@pytest.mark.parametrize("problem", [
    "partial", "duplicate", "unfinished", "stale", "price", "volume", "nonfinite",
    "schema", "offline",
])
def test_failed_refresh_preserves_verified_snapshot(tmp_path, klines, problem):
    meta, original = market.refresh(tmp_path)
    rows = klines["SOLUSDT"]
    if problem == "partial":
        rows.pop()
    elif problem == "duplicate":
        rows[1] = rows[0]
    elif problem == "unfinished":
        rows[-1][6] += DAY_MS
    elif problem == "stale":
        for row in rows:
            row[0] -= DAY_MS
            row[6] -= DAY_MS
    elif problem == "price":
        rows[4][2] = "1"
    elif problem == "volume":
        rows[-2][5] = "0"
    elif problem == "nonfinite":
        rows[8][5] = "inf"
    elif problem == "schema":
        rows[0].pop()
    else:
        klines["SOLUSDT"] = None

    with pytest.raises((ValueError, requests.Timeout)):
        market.refresh(tmp_path)
    restored, features = market.load_market(tmp_path)
    assert restored == meta
    pd.testing.assert_frame_equal(original, features)


def test_clock_skew_rejected(tmp_path, klines, monkeypatch):
    monkeypatch.setattr(market, "_now", lambda: NOW + pd.Timedelta(days=1))
    with pytest.raises(ValueError, match="clock"):
        market.refresh(tmp_path)
    with pytest.raises(FileNotFoundError):
        market.load_market(tmp_path)


def test_corrupt_gold_fails_closed(tmp_path, klines):
    meta, _ = market.refresh(tmp_path)
    path = tmp_path / "snapshots" / meta["snapshot_id"] / "gold.parquet"
    path.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="checksum"):
        market.load_market(tmp_path)


def test_legacy_csv_dates_requests_and_never_publishes_partial_results(
    tmp_path, klines, monkeypatch
):
    from src.extractors import binance

    started = {}

    def fetch(symbol, interval, limit):
        started[symbol] = pd.Timestamp.now(tz="UTC")
        if klines[symbol] is None:
            raise requests.Timeout("offline")
        return binance.parse_klines(klines[symbol], symbol)

    path = tmp_path / "legacy.csv"
    monkeypatch.setattr(binance, "fetch_binance_ohlcv", fetch)
    monkeypatch.setattr(binance.time, "sleep", lambda _: None)
    binance.save_daily_csv(path)
    original = path.read_bytes()
    data = pd.read_csv(path)
    for symbol, subset in data.groupby("symbol"):
        assert subset.captured_at.nunique() == 1
        assert pd.Timestamp(subset.captured_at.iloc[0]) <= started[symbol]

    klines["ETHUSDT"] = None
    with pytest.raises(requests.Timeout):
        binance.save_daily_csv(path)
    assert path.read_bytes() == original


def test_two_daily_closes_end_to_end(tmp_path, klines, monkeypatch, clock):
    """Replace only the exchange and clocks. Use actual fitting and storage."""
    from src import ledger

    monkeypatch.setattr(ledger, "_now", lambda: clock["now"])
    # Include both Up and Non-up labels in this otherwise rising fixture.
    for rows in klines.values():
        for row in rows[::3]:
            row[4] = str(int(row[1]) - 1)
    first, _ = market.refresh(tmp_path)
    assert ledger.issue(tmp_path) == 3
    assert ledger.evaluate(tmp_path) == 0
    assert ledger.latest_report(tmp_path)["training_count"] == 2115

    # Roll forward by exactly one day and observe a flat close in every pair.
    for rows in klines.values():
        rows.pop(0)
        last = rows[-1].copy()
        last[0] += DAY_MS
        last[6] += DAY_MS
        rows.append(last)
    clock["now"] = CUTOFF + market.DAY
    second, _ = market.refresh(tmp_path)
    assert ledger.evaluate(tmp_path) == 3
    assert ledger.issue(tmp_path) == 3
    assert ledger.evaluate(tmp_path) == 0
    history = ledger.history(tmp_path)
    assert history.status.tolist() == ["Pending"] * 3 + ["Evaluated"] * 3
    settled = history.tail(3)
    assert settled.snapshot_id.eq(first["snapshot_id"]).all()
    assert settled.outcome_snapshot.eq(second["snapshot_id"]).all()
    assert settled.actual_direction.eq("Non-up").all()
    assert settled.actual_return.eq(0).all()

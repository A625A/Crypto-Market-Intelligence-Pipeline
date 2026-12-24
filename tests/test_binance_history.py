from hashlib import sha256
import io
import zipfile

import pandas as pd
import pytest

from src.extractors import binance_history as history

DAY = 86_400_000
START = 1_502_928_000_000  # 2017-08-17


def month_file(days, unit=1):
    rows = [f"{(START + d * DAY) * unit},1.0,3.0,0.5,2.0,10.0,{(START + (d + 1) * DAY) * unit - 1},20.0,5,4.0,8.0,0" for d in days]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("month.csv", "\n".join(rows) + "\n")
    return buffer.getvalue()


def serve(monkeypatch, content, checksum=None):
    checksum = checksum or sha256(content).hexdigest()
    monkeypatch.setattr(history, "_download", lambda url: (
        f"{checksum}  month.zip".encode() if url.endswith("CHECKSUM") else content))


def test_a_month_becomes_daily_candles(monkeypatch):
    serve(monkeypatch, month_file([0, 1]))
    candles = history.fetch_month("BTCUSDT", "2017-08")
    assert list(candles["open_time"]) == list(pd.date_range("2017-08-17", periods=2, tz="UTC"))
    assert list(candles["close"]) == [2.0, 2.0]


def test_microseconds_give_the_same_candles(monkeypatch):
    serve(monkeypatch, month_file([0, 1]))
    expected = history.fetch_month("BTCUSDT", "2017-08")
    serve(monkeypatch, month_file([0, 1], unit=1000))
    pd.testing.assert_frame_equal(history.fetch_month("BTCUSDT", "2017-08"), expected)


def test_a_damaged_file_is_refused(monkeypatch):
    serve(monkeypatch, month_file([0]), checksum="0" * 64)
    with pytest.raises(ValueError, match="checksum"):
        history.fetch_month("BTCUSDT", "2017-08")


def test_a_missing_day_saves_nothing(monkeypatch, tmp_path):
    serve(monkeypatch, month_file([0, 2]))
    monkeypatch.setattr(history, "FIRST_MONTHS", {"BTCUSDT": history.LAST_MONTH})
    with pytest.raises(ValueError, match="missing"):
        history.collect_history(tmp_path / "history.parquet")
    assert not list(tmp_path.iterdir())

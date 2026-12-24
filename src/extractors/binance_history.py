"""Get years of daily prices from Binance's public archive.

The live API stops at 1,000 days per request, while the archive has one small
file per coin and month. Every file is checked against Binance's own checksum.
"""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
import logging
from pathlib import Path
import zipfile

import pandas as pd
import requests

from src.extractors.binance import parse_klines
from src.storage import save


logger = logging.getLogger(__name__)
HISTORY_PATH = Path(__file__).resolve().parents[2] / "data/processed/binance_history.parquet"
# The storage behind data.binance.vision.
URL = ("https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/spot/monthly/"
       "klines/{symbol}/1d/{symbol}-1d-{month}.zip")
FIRST_MONTHS = {"BTCUSDT": "2017-08", "ETHUSDT": "2017-08", "SOLUSDT": "2020-08"}
LAST_MONTH = "2026-11"


def fetch_month(symbol, month) -> pd.DataFrame:
    """One coin's daily candles for one month."""
    url = URL.format(symbol=symbol, month=month)
    content = _download(url)
    if sha256(content).hexdigest() != _download(url + ".CHECKSUM").decode().split()[0]:
        raise ValueError(f"{symbol} {month}: file does not match Binance's checksum.")
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        lines = archive.read(archive.namelist()[0]).decode().split()
    rows = [json.loads(f"[{line}]") for line in lines]
    if rows[0][0] > 10**14:  # From 2025 on, the archive counts in microseconds.
        for row in rows:
            row[0], row[6] = row[0] // 1000, row[6] // 1000
    return parse_klines(rows, symbol)


def collect_history(path=HISTORY_PATH) -> pd.DataFrame:
    """Save every coin's daily candles, or nothing if any day is missing."""
    wanted = [(symbol, str(month)) for symbol, first in FIRST_MONTHS.items()
              for month in pd.period_range(first, LAST_MONTH, freq="M")]
    with ThreadPoolExecutor(max_workers=8) as pool:
        candles = pd.concat(pool.map(lambda pair: fetch_month(*pair), wanted), ignore_index=True)

    for symbol, coin in candles.groupby("symbol"):
        if not coin["open_time"].diff().dropna().eq(pd.Timedelta(days=1)).all():
            raise ValueError(f"{symbol}: missing or repeated days.")
    save(candles, path)
    logger.info("Saved %s rows to %s", len(candles), path)
    return candles


def _download(url):
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    return response.content


if __name__ == "__main__":
    collect_history()

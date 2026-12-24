"""
    Fetch OHLCV candles for one Binance trading pair.

    Args:
        symbol: Trading pair such as "BTCUSDT" or "ETHUSDT".
        interval: Candle interval, such as "1d", "1h", or "15m".
        limit: Number of candles to fetch. Binance allows up to 1000.

    Returns:
        DataFrame with OHLCV candles and Binance volume/trade metadata.
"""

import logging
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_PATH = PROJECT_ROOT / "data/raw/binance_ohlcv_raw.csv"
API = "https://api.binance.com/api/v3"
SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")


def fetch_binance_ohlcv(symbol, interval="1d", limit=730):

    url = f"{API}/klines"
    params = {
        "symbol": symbol,
        "interval": interval,
        "limit": limit,
    }

    logger.info("Fetching OHLCV data for %s", symbol)

    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()

    return parse_klines(response.json(), symbol)


def parse_klines(data, symbol):
    """Decode a public spot response, whether freshly fetched or archived."""

    df = pd.DataFrame(
        data,
        columns=[
            "open_time",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "close_time",
            "quote_asset_volume",
            "number_of_trades",
            "taker_buy_base_asset_volume",
            "taker_buy_quote_asset_volume",
            "ignore",
        ],
    )

    df["symbol"] = symbol

    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    df["close_time"] = pd.to_datetime(df["close_time"], unit="ms", utc=True)

    numeric_columns = [
        "open",
        "high",
        "low",
        "close",
        "volume",
        "quote_asset_volume",
        "taker_buy_base_asset_volume",
        "number_of_trades",
        "taker_buy_quote_asset_volume",
    ]

    df[numeric_columns] = df[numeric_columns].apply(pd.to_numeric, errors="coerce")

    df = df.drop(columns=["ignore"])

    return df


def save_daily_csv(path=RAW_PATH):
    """Publish the legacy CSV only after every request has succeeded."""
    all_data = []

    for symbol in SYMBOLS:
        # A request spanning midnight may contain the still-open prior candle.
        captured_at = pd.Timestamp.now(tz="UTC")
        df = fetch_binance_ohlcv(symbol, interval="1d", limit=730)
        if len(df) != 730 or df.open_time.duplicated().any():
            raise ValueError(f"{symbol}: incomplete daily history")
        df["captured_at"] = captured_at
        all_data.append(df)
        time.sleep(0.2)

    ohlcv_df = pd.concat(all_data, ignore_index=True)

    logger.info("Dataset shape: %s", ohlcv_df.shape)
    logger.info("Rows per symbol:\n%s", ohlcv_df["symbol"].value_counts())

    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as temp:
        staged = Path(temp) / path.name
        ohlcv_df.to_csv(staged, index=False)
        staged.replace(path)
    logger.info("Saved OHLCV data to %s", path)


if __name__ == "__main__":
    save_daily_csv()

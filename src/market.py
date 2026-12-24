"""Publish complete Binance spot snapshots. Reads and replay never contact Binance."""

from hashlib import sha256
import json
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import numpy as np
import pandas as pd
import requests

from src.extractors.binance import API, SYMBOLS, parse_klines
from src.features.candle_features import add_candle_features

logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1] / "data/prototype"
FEATURES = ["return_1d", "return_7d", "volatility_24d", "high_low_range", "volume_change_1d"]
DAYS = 730
WARMUP = 24
DAY = pd.Timedelta(days=1)


def _now():
    return pd.Timestamp.now(tz="UTC")


def _closed_candles(path, symbol, cutoff):
    rows = json.loads(path.read_bytes())
    if not isinstance(rows, list) or len(rows) != DAYS or any(
        not isinstance(row, list) or len(row) != 12 for row in rows
    ):
        raise ValueError(f"{symbol}: expected {DAYS} complete Binance daily klines.")

    candles = parse_klines(rows, symbol)
    # Requiring the exact UTC grid catches duplicates, gaps, stale and partial days.
    expected = pd.date_range(end=cutoff - DAY, periods=DAYS)
    if not (candles.open_time == expected).all() or not (
        candles.close_time == expected + DAY - pd.Timedelta(milliseconds=1)
    ).all():
        raise ValueError(f"{symbol}: daily timestamps do not match closed UTC days.")

    values = candles.drop(columns=["open_time", "close_time", "symbol"])
    if not np.isfinite(values.to_numpy()).all() or (values < 0).any().any():
        raise ValueError(f"{symbol}: invalid prices, volumes or trade counts.")
    valid = (
        (candles.low > 0)
        & (candles.low <= candles[["open", "close"]].min(axis=1))
        & (candles.high >= candles[["open", "close"]].max(axis=1))
        & (candles.volume > 0)  # Prior volume is a denominator in Gold.
        & (candles.number_of_trades % 1 == 0)
        & (candles.taker_buy_base_asset_volume <= candles.volume)
        & (candles.taker_buy_quote_asset_volume <= candles.quote_asset_volume)
    )
    if not valid.all():
        raise ValueError(f"{symbol}: invalid OHLC range, trade count or volume.")
    return candles


def _derive(folder, cutoff):
    silver, gold = [], []
    for symbol in SYMBOLS:
        candles = _closed_candles(folder / "bronze" / f"{symbol}.json", symbol, cutoff)
        silver.append(candles)
        features = add_candle_features(candles).iloc[WARMUP:]
        gold.append(features[["symbol", "open_time", "close", *FEATURES]])

    panel = pd.concat(gold, ignore_index=True)
    if not np.isfinite(panel[FEATURES].to_numpy()).all():
        raise ValueError("Gold features are incomplete after warmup.")
    return pd.concat(silver, ignore_index=True), panel


def refresh(root=ROOT):
    """Publish all three assets together or leave the last good pointer untouched."""
    response = requests.get(f"{API}/time", timeout=10)
    response.raise_for_status()
    server = pd.Timestamp(response.json()["serverTime"], unit="ms", tz="UTC")
    cutoff = server.normalize()
    now = _now()
    if abs(server - now) > pd.Timedelta(seconds=30) or cutoff != now.normalize():
        raise ValueError("Binance and local clock disagree. Check system time and retry.")

    snapshot_id = uuid4().hex
    snapshots = root / "snapshots"
    snapshots.mkdir(parents=True, exist_ok=True)
    params = {"interval": "1d", "limit": DAYS, "endTime": cutoff.value // 10**6 - 1}
    extracted = {}
    with TemporaryDirectory(dir=root) as temp:
        folder = Path(temp) / snapshot_id
        bronze = folder / "bronze"
        bronze.mkdir(parents=True)
        for symbol in SYMBOLS:
            response = requests.get(
                f"{API}/klines", params={"symbol": symbol, **params}, timeout=15
            )
            response.raise_for_status()
            (bronze / f"{symbol}.json").write_bytes(response.content)
            extracted[symbol] = _now().isoformat()

        candles, features = _derive(folder, cutoff)
        candles.to_parquet(folder / "silver.parquet", index=False)
        features.to_parquet(folder / "gold.parquet", index=False)
        checksums = {
            str(file.relative_to(folder)): sha256(file.read_bytes()).hexdigest()
            for file in folder.rglob("*") if file.is_file()
        }
        refreshed_at = _now()
        if refreshed_at.normalize() != cutoff:
            raise ValueError("UTC day changed during refresh. Please retry.")
        meta = {
            "snapshot_id": snapshot_id,
            "producer": "market-v0.1",
            "source": f"{API}/klines",
            "params": params,
            "server_time": server.isoformat(),
            "cutoff": cutoff.isoformat(),
            "extracted_at": extracted,
            "refreshed_at": refreshed_at.isoformat(),
            "silver_rows": len(candles),
            "gold_rows": len(features),
            "sha256": checksums,
        }
        (folder / "manifest.json").write_text(json.dumps(meta, indent=2))
        folder.rename(snapshots / snapshot_id)
        # Readers see the old or the new complete directory, never a mix.
        pointer = Path(temp) / "latest"
        pointer.write_text(snapshot_id)
        pointer.replace(root / "latest")

    logger.info("event=market_published snapshot=%s cutoff=%s rows=%d",
                snapshot_id, cutoff, len(features))
    return meta, features


def load_market(root=ROOT, snapshot_id=None):
    """Return verified metadata and Gold. A pinned ID reads an older publication."""
    if snapshot_id is None:
        snapshot_id = (root / "latest").read_text()
    folder = root / "snapshots" / snapshot_id
    meta = json.loads((folder / "manifest.json").read_text())
    if meta["snapshot_id"] != snapshot_id or meta["producer"] != "market-v0.1":
        raise ValueError("Unexpected snapshot ID or market version.")
    for name, digest in meta["sha256"].items():
        if sha256((folder / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Snapshot checksum failed for {name}. Refresh market data.")
    return meta, pd.read_parquet(folder / "gold.parquet")


def load_candles(meta, root=ROOT):
    """The full daily candles behind a snapshot that load_market has just verified."""
    return pd.read_parquet(root / "snapshots" / meta["snapshot_id"] / "silver.parquet")


def replay(snapshot_id, root=ROOT):
    """Recompute predictors from preserved bytes using only the original cutoff."""
    meta, _ = load_market(root, snapshot_id)
    _, features = _derive(root / "snapshots" / snapshot_id, pd.Timestamp(meta["cutoff"]))
    return features

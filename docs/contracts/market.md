# Market snapshots v0.1

`src.market.refresh()` publishes a single coherent Binance spot sample under
`data/prototype/snapshots/<snapshot_id>/`. Public endpoint responses stay local.
The three pairs are BTCUSDT, ETHUSDT and SOLUSDT. No field in Silver or Gold
may be null. Timestamps are UTC. Prices are USDT per base unit.

| Contract | Grain and key within a snapshot | Content and validation |
|---|---|---|
| M1 Bronze | One `bronze/<symbol>.json` per pair | Original response body bytes from `/api/v3/klines`. The manifest records UUID, producer, endpoint, query, server time, per-pair extraction times, cutoff, refresh time, counts and SHA-256 file hashes. |
| M2 Silver | `silver.parquet`, unique (symbol, open_time) | Exactly 730 consecutive daily rows per pair, ordered by UTC open. Close time is next midnight minus 1 ms. Require positive OHLC within low/high, positive base volume, nonnegative quote volume, integer trade count and nonnegative taker volumes bounded by totals. All numbers finite. Binance's unused final field remains in Bronze. |
| M3 Gold | `gold.parquet`, same key | 706 rows per pair after 24 days of warmup. Keep close, fractional 1- and 7-day close returns, sample SD of 24 daily log returns, (high − low)/close and fractional 1-day volume change. Compute per asset, ending on the row's day. Require all finite. No labels. |

The cutoff is UTC midnight starting the current day by exchange time. The
request ends 1 ms earlier. Reject disagreement on UTC date or clock skew
over 30 seconds, a date change during collection, any incomplete panel or
request failure. Never fill gaps. Historical closes reflect Binance's version
at extraction. A later download cannot prove availability or lack of
revisions on the original day.

The app atomically replaces `data/prototype/latest` only after staging all
three layers. Corrections create fresh IDs. Failed attempts leave the prior
pointer usable. `load_market(snapshot_id=...)` verifies archived file hashes
and returns metadata and Gold without advancing the pointer. For recovery,
stop refreshes, verify a good ID, then atomically replace the pointer file
with that ID. A stale snapshot is for inspection only.

To check replay independently of wall time, compare
`src.market.replay(snapshot_id)` with the pinned Gold frame. Run
`.venv/bin/python -m pytest tests/test_market_snapshot.py` for M1–M3,
including malformed responses, immutable history and failure recovery.

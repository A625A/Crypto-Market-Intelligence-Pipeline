# Source review · 2026-12-23 UTC

Observed locally against base aa4087e. No prior full audit report was found
in the project. The existing scripts and files support a narrower conclusion
than an overall completion percentage.

| Source | Evidence and limitation | Decision |
|---|---|---|
| Binance spot | Original cleaned grid had 729 days per pair ending Sep 17, 2026. Candle features stopped Sep 16. Older CSV extraction lacked capture times. A new public [daily klines](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints) sample passed 2,190 unique candle checks and yielded 2,118 complete predictors with zero nulls. | Use only validated closed days. Preserve originals and hashes in the local manifest. |
| CoinGecko | 1,089 matching feature rows of 2,187 in the old combined dataset. Daily alignment alone cannot prove availability. | Exclude. |
| FRED | 2,124 matches. Seven vintage bounds end Sep 18, 2026. Filtering on today's date changed replay. The fixed replay matches the 708 saved dates. | Freeze captured cutoff, retain existing one-day lag. Exclude from live experiment. |
| Fear & Greed | 2,187 matches, release timing still unverified. | Exclude. |
| NewsAPI and FinBERT | One dated collection on Oct 5, 2026 contained three scans and 157 cleaned rows. The older 114 articles have no recorded retrieval. No sustained prospective history. | Preserve ADR 0001. [Options, costs and sources](../.scratch/daily-forecast/research.md). |

Reproduce coverage on the original local files with this read-only check.

```python
import pandas as pd
old = pd.read_parquet("data/processed/modeling_dataset.parquet")
old.groupby("symbol")[old.filter(regex="^has_").columns].sum()
```

Inspect the [market contract](contracts/market.md) and [results](evaluation/results.md)
for snapshot identity and replay. Treat provider access as distinct from
redistribution rights. No redistribution license has been verified for the
market or auxiliary inputs. Keep raw data, licensed models and API keys local.
No collection was scheduled. For an approved development trial use the existing
NewsAPI command in [news.md](news.md) with a local key and inspect all three scan statuses.

# News collection and daily news features

News is collected and scored on its own. It feeds neither the dashboard nor the
combined dataset. [ADR 0001](adr/0001-separate-predictive-and-exploratory-news.md) says why.
Run every command from the repository root.

## NewsAPI snapshot collection

The collector saves one immutable file per BTC/ETH/SOL scan under
`data/raw/newsapi/<UTC-run-id>-<random-suffix>/<symbol>.json`. It preserves prior
runs and leaves the legacy `data/raw/newsapi_raw.json` untouched. Set `NEWSAPI_KEY`
in your environment or root `.env`; importing the module requires no key.

**This command spends live API quota:**

```bash
python -m src.extractors.newsapi
# Optional: lower the per-asset request allowance or change the publication lookback.
python -m src.extractors.newsapi --lookback-days 3 --max-requests 5
```

Defaults: three publication days, English titles/descriptions, newest first,
100 results per page, 30-second request timeout, and at most ten requests per
asset including retries. Full asset names match directly; ticker matches require
cryptocurrency context. Query text and version are saved. `--output-dir` changes
the snapshot root; `--cutoff-hour` changes the default 23:00 UTC cutoff and must
match the feature builder. No scheduler is installed.

**More than 100 results:** the collector never requests page 2, which limited
NewsAPI plans may refuse. Results arrive newest first, so it repeats the search
with `to` set one second after the oldest article received, until nothing older
remains. The one-second overlap keeps articles that share a timestamp; repeats
are stored once. For example, 250 results normally take three requests. The scan
is `success` only if every response is full and the distinct article count equals
the first reported total. The method is the same on every plan.

Publication bounds are fixed at run start: `from = run start - lookback days`,
`to = run start`. These are search filters, not evidence of when delayed articles
became available. API restrictions still apply. Do not subtract or add an assumed
provider delay to manufacture historical retrieval times.

Each file contains this structure (illustrative BTC successful empty scan;
actual timestamps and IDs are generated during the run):

```json
{
  "collections": [{
    "run_id": "20261004T230000000000Z-<random-suffix>",
    "symbol": "BTCUSDT",
    "query": "bitcoin OR (BTC AND (crypto OR cryptocurrency OR blockchain OR bitcoin OR ethereum OR solana))",
    "query_version": "direct-assets-v1",
    "search_parameters": {
      "q": "bitcoin OR (BTC AND (crypto OR cryptocurrency OR blockchain OR bitcoin OR ethereum OR solana))",
      "language": "en",
      "searchIn": "title,description",
      "sortBy": "publishedAt",
      "pageSize": 100,
      "page": 1,
      "from": "2026-10-01T23:00:00+00:00",
      "to": "2026-10-04T23:00:00+00:00"
    },
    "run_started_at": "2026-10-04T23:00:00+00:00",
    "retrieved_at": "2026-10-04T23:00:02+00:00",
    "window_start": "2026-10-04T23:00:00+00:00",
    "window_end": "2026-10-05T23:00:00+00:00",
    "status": "success",
    "stop_reason": "complete",
    "attempts": [{
      "page": 1,
      "to": "2026-10-04T23:00:00+00:00",
      "attempt": 1,
      "requested_at": "2026-10-04T23:00:00+00:00",
      "responded_at": "2026-10-04T23:00:01+00:00",
      "http_status": 200,
      "total_results": 0,
      "article_count": 0,
      "error": null
    }],
    "response": {"status": "ok", "totalResults": 0, "articles": []}
  }]
}
```

`response` is a constructed combined response, not an untouched individual API
page. Articles retain the received fields and order; repeats caused by window
overlap are stored once. `totalResults` is the first reported total. Each attempt
records its own `to` bound, total and article count; error responses can add a sanitized
`message`. A failed/skipped scan without a valid page has `response.status=error`,
`totalResults=null`, and an empty article list. Its coverage is never successful.

The collector retries connection failures, timeouts and HTTP 5xx twice (2s, 5s)
within the request allowance. Other asset errors end that scan and allow the
next asset to run. HTTP 401/403/429 or shared API-key/quota error codes stop all
requests and save skipped outcomes for the remaining assets. Mismatched totals,
duplicate URLs within a response, exhausted budgets, more than 100 articles in
one second, and responses with fewer articles than reported (`short_page`) leave
scans incomplete. No quota-reset waiting occurs. These checks audit the responses received;
NewsAPI does not provide a frozen search index, and these checks cannot establish
internet-wide coverage or detect every index change.

Snapshot saving first durably checkpoints the payload, then records the UTC clock
and writes the complete envelope. The final file is published with an atomic
no-overwrite hard link. The private checkpoint is removed when saving exits, including on a handled
write failure; an abrupt process interruption may leave private files behind.
`retrieved_at` means payload preservation, not the later envelope publication.
Private `.pending-*` files are not inputs to the cleaner. Write errors stop the
run and can discard the current unpublished scan; previously completed asset
files remain. A process interruption can lose
the current unsaved scan, which remains missing coverage. Local filesystem
support for file/directory syncing and hard links is required.

Each outcome belongs to the first cutoff at or after payload preservation. A
23:00 launch normally finishes in the following day's availability window.
Repeated runs in the same window do not erase failed scans: downstream coverage
can remain incomplete even after a later success. The command exits 0 only when
all collector scans succeed, otherwise 1; cleaner validation may still reject
individual articles from successful scans.

Supply **all completed snapshots** to the existing cleaner, including failures.
This local-only example discovers only final asset files, excluding private
checkpoints, and does not call NewsAPI:

```python
from pathlib import Path
from src.transformers.clean_newsapi import create_clean_newsapi

snapshots = sorted(Path("data/raw/newsapi").glob("*/*USDT.json"))
if not snapshots:
    raise FileNotFoundError("No NewsAPI snapshots collected yet")
create_clean_newsapi(snapshots, "data/processed/newsapi")
```

The existing daily feature command then reads that cleaned history. Routine
collector tests make no network calls:

```bash
python -m pytest -q tests/test_newsapi_extractor.py tests/test_newsapi_pipeline.py
```

## NewsAPI cleanup and daily features

The NewsAPI transformation produces standalone daily features for BTCUSDT,
ETHUSDT, and SOLUSDT. Activity and financial tone are separate columns. News
is not yet joined into the combined modeling dataset, and no predictive model
is trained by this step.

Install the optional local sentiment runtime:

```bash
python -m pip install -r requirements-news.txt
```

The cleaner accepts saved raw NewsAPI responses; it makes no API calls. Existing
legacy snapshots can be cleaned for exploration, but their absent retrieval
metadata cannot establish historical predictive eligibility.

For predictive features, provide a JSON object with a `collections` list. Each
entry describes one asset's **entire configured query scan**, with pages already
combined. The included synthetic example is
`tests/fixtures/newsapi/recorded_collections.json`. Required fields are:

| Field | Meaning |
|---|---|
| `run_id`, `symbol`, `query` | Recorded run, BTCUSDT/ETHUSDT/SOLUSDT query, and query text/version |
| `window_start`, `window_end` | Intended availability window, with explicit UTC offsets; normally consecutive 23:00 cutoffs |
| `retrieved_at` | Actual timestamp at which this response was successfully retrieved and preserved, not its scheduled start |
| `status` | `success`, `incomplete`, or `failed` for the whole configured scan |
| `response` | NewsAPI `status`, `totalResults`, and combined `articles` |

These availability windows are not NewsAPI publication-date search bounds.
The producer must supply truthful scan evidence. The transformer validates
required metadata and flags API errors, truncated result counts, and malformed
articles; it cannot independently prove that a producer executed every query.
A successful scan means coverage of the configured query, not all internet news.

Run the included example (synthetic news, no API credentials):

```bash
python -m src.transformers.clean_newsapi \
  --input tests/fixtures/newsapi/recorded_collections.json \
  --output-dir data/processed/newsapi-demo
python -m src.features.news_features \
  --clean-dir data/processed/newsapi-demo \
  --output-dir data/processed/features/newsapi-demo \
  --start-date 2026-09-29 --end-date 2026-09-30
```

The cleaner's default input is `data/raw/newsapi_raw.json`; repeat `--input` to
supply the complete saved snapshot history. Do not process only the newest
snapshot when reconstructing first retrieval. The default cleaned directory is
`data/processed/newsapi`; the default feature directory is
`data/processed/features/newsapi`. Explicit paths override these repo-root defaults.

The first scoring run downloads the public FinBERT checkpoint into the ignored
`models/news-finbert` directory. Subsequent runs can use `--offline-model` to
require cached weights. Inference runs locally on CPU; article text is not sent
to a hosted model. Both tokenizer and model are pinned to revision
`4556d13015211d73dccd3fdd39d39232506f3e43` of `ProsusAI/finbert`.

**Timing:** row t uses articles first retrieved and saved in
`(23:00 UTC on t-1, 23:00 UTC on t]`. A record saved at 23:00:01 on t belongs to
t+1's window. Starting collection at 23:00 ordinarily makes its results too
late for that day's cutoff. `--cutoff-hour` changes the source-specific cutoff;
collection metadata must describe the matching windows. The existing market
prediction target remains close[t+1]/close[t]-1 and is not modified here.

**Cleaning:** normalize aware timestamps to UTC, require a valid publication
time, remove URL fragments and common tracking parameters, and deduplicate
article versions. Keep text revisions and first-observed asset associations.
Direct asset names are matched case-insensitively; bare uppercase tickers require
crypto context in the title or description. These conservative English-text
rules are inspectable heuristics, not a trained relevance classifier. Legitimate
multi-asset articles appear once per relevant asset; query membership alone is
not relevance evidence. Separate publishers remain separate articles.

**Feature outputs:**

- Cleaned `articles.parquet`: article/version/asset identity, source, URL, title,
  description, `published_at`, version `retrieved_at`, and asset association's
  `first_retrieved_at`.
- `collections.parquet` and `rejected.parquet`: scan evidence and rejected raw
  records with reasons.
- `news_features.parquet`: unique date/asset rows with the cutoff, coverage flag,
  article/source counts, `estimated_distinct_story_count`, repeated coverage,
  mean age and time since first retrieval in hours, and separate mean positive,
  negative, neutral scores and scored-text counts for titles and descriptions.
- `article_features.parquet`: selected eligible article versions, scores, and
  inspectable story assignments underlying complete daily rows.
- `metadata.json` and Parquet metadata: cutoff, rule version, grouping parameters,
  pinned scorer and tokenizer revisions, preprocessing, and runtime versions.

Story grouping uses normalized headline similarity of at least 0.92 within
36 publication hours, separately for each asset/day. It estimates events and
may miss paraphrases or merge similar reports. Future articles cannot regroup
past daily rows. Financial tone is text-level sentiment, not asset-specific
sentiment or a probability of rising prices. Missing descriptions remain null;
only scored descriptions enter their averages. Texts are truncated to 512 tokens.

Confirmed zero-article windows have zero counts and null age/sentiment averages.
Incomplete, failed, or missing collection preserves all requested asset/date
rows with null aggregates and a false coverage flag. Unknown retrieval times
never enter predictive rows. Scoring errors abort output publication rather
than masquerading as neutral sentiment. Builds finish computation and temporary
serialization before replacing existing output files.

Routine tests use deterministic sentiment adapters and no network. Run the
separate real-model smoke test after installing the optional runtime:

```bash
RUN_FINBERT_SMOKE=1 python -m pytest -q tests/test_finbert_smoke.py
```

A small synthetic smoke check verifies positive profit-growth text and negative
loss/bankruptcy text. It is a wiring check, not evidence of crypto sentiment
accuracy or predictive value. Model training, baseline availability audits,
walk-forward evaluation, scheduling, news decay, and dataset integration remain
separate work.

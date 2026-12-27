# Crypto Market Intelligence Pipeline

This Python project collects daily prices for **Bitcoin, Ethereum and Solana** and
makes three guesses about tomorrow: how big the move will be, between which two
prices each coin will close, and whether it goes up or down. Then it checks itself.

**Two of the three guesses passed their tests. Up or down did not, and this page shows both.**

![Dashboard with one row per coin: price range, up or down call, and expected move](docs/images/dashboard.png)

*Real Binance prices up to 30 November 2026. The record shown is a replay on past
days, not live forecasts.*

## What works, and how I know

The two guesses that work were tested on past days kept aside for one final exam.
The rules were written down first, and each exam ran once.

| Guess for tomorrow | How it is made | Result |
|---|---|---|
| **Size of the move** | Average of the last 7 daily moves, up or down | Misses by 1.73 points. "Same as today" misses by 2.14 ([test](docs/evaluation/final-exam.md)) |
| **80% price range** | The last close, plus and minus how far prices usually stray | 80.0% of 4,290 closes landed inside ([test](docs/evaluation/price-range.md)) |
| **Up or down** | Logistic regression on five price features | Close to a coin flip, so it is shown but not trusted ([test](docs/evaluation/move-size.md)) |

## What I tested and dropped

| Idea | What happened |
|---|---|
| [Fear & Greed index for up or down](docs/evaluation/direction-signals.md) | Slightly worse than prices alone |
| [News tone and volume for up or down](docs/evaluation/direction-signals.md) | Slightly worse than prices alone |
| [Learning from every year since 2017](docs/evaluation/longer-history.md) | 52.6% of days right against 51.1% for a simple guess, which could be luck |
| [Buying pressure for up or down](docs/evaluation/buying-pressure.md) | 51.2% of days right with it, 51.9% without |
| [All four data sources in one model](docs/baseline_results.md) | At best tied with predicting no change, even after tuning with Optuna |
| [VIX and Fear & Greed for move size](docs/evaluation/move-size-clues.md) | Missed by 1.55 points. The 7-day average misses by 1.50 |
| [Betting half on risky days, on paper](docs/evaluation/final-exam.md) | Almost the same as simply betting less every day |

## What I learned

- **Direction is almost a coin flip.** Whatever I added, the up or down call stayed
  close to 50%. Now I understand why hedge funds go looking for unusual data, like
  pictures of a factory from above, to get an edge.
- **Size is easier than direction.** Wild days tend to follow wild days, so a
  simple 7-day average says something real about tomorrow.
- **More data is not more information.** Each new source gave the model more ways to
  learn noise.
- **A test needs a control group.** Without one, I could not tell if a new input
  helped or if the model around it did.

## How it works

```mermaid
flowchart TD
    subgraph daily [Daily dashboard]
        B[Binance prices] --> M[Check every day, save all coins or nothing]
        M --> S[Move size]
        M --> R[80% price range]
        M --> F[Up or down]
        F --> L[(Saved forecasts and scores)]
        S --> A[Dashboard]
        R --> A
        L --> A
    end
    subgraph research [Research dataset]
        X[Binance, CoinGecko, FRED, Fear & Greed] --> C[Clean and add features]
        C --> T[(One row per coin and day)]
        T --> P[Baseline models]
    end
```

The dashboard needs only Binance. The other sources stay in the research dataset,
because none of them has improved a guess so far.

**How it avoids fooling itself**

- **No looking ahead.** Models learn from the past and are tested on the days that
  follow. Economic data counts only from the day after it was published.
- **No rewriting history.** A forecast is saved before the day closes and can't be
  changed. Its result is stored separately.
- **No partial data.** If one coin or step fails, the run stops and nothing half-finished is saved.

## Run it

You need Python 3.13. The dashboard needs no account or key.

```bash
git clone https://github.com/A625A/Crypto-Market-Intelligence-Pipeline.git
cd Crypto-Market-Intelligence-Pipeline
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt

python -m streamlit run app.py    # the dashboard
python -m pytest -q               # the tests, no internet needed
```

To rebuild the research dataset and its baseline models with one command, copy
`.env.example` to `.env`, add your FRED and CoinGecko keys, and run:

```bash
python -m src.run_pipeline
```

## Where things are

| Path | What is there |
|---|---|
| `app.py`, `src/dashboard.py`, `src/charts.py` | The dashboard |
| `src/market.py` | Downloads and checks prices |
| `src/move_size.py`, `src/price_range.py`, `src/forecasting.py` | The three guesses |
| `src/ledger.py` | Saves forecasts and scores them |
| `src/extractors/`, `src/transformers/`, `src/features/` | Collect, clean and prepare each source |
| `src/run_pipeline.py`, `src/models/` | The one-command run and the baseline models |
| `docs/evaluation/` | Every test and its result |

More detail: [data pipeline](docs/data-pipeline.md), [news collection](docs/news.md),
[using the dashboard](docs/dashboard.md#daily-use), [design decisions](docs/adr/).

## Limits

- This is a learning project, not financial advice. It places no orders.
- The live record is only a few days old, so the results above come from past days.
- One close in five should land outside the 80% range, sometimes far outside.

## License

The code is under the [MIT License](LICENSE). The IBM Plex Sans fonts in `static/` keep
their own [SIL Open Font License](static/ibm-plex-LICENSE.txt), and data from outside
sources stays under each provider's terms.

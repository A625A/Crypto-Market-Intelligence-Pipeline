# Dashboard design

**The bet, written first.** This is a research monitor for a daily forecast. What
matters most is comparing three coins at a glance and checking whether the model
deserves any trust. So the page is built from aligned numbers and charts with real
axes, the way trading and research tools are, not from big headlines.

**What it borrows, and from where**

| Borrowed | From | Why |
|---|---|---|
| Coins as rows, numbers lined up on the right | Trading watchlists | You compare down a column, not across three cards |
| Daily candles with the price scale on the right | Trading platforms | Shows each day's range, not only its close |
| A lower pane on the same dates as the candles | Trading platforms | You see what the price did on the days the model was right or wrong |
| Sample size, 95% range and simple guesses beside every score | Quant research reports | A hit rate alone says nothing about luck |
| Reliability and running gain over a coin flip | Forecast evaluation | Tests the probabilities, not only the calls |

**Each color has one meaning.** Everything else is grey.

| Color | Means |
|---|---|
| Green and red | The price rose or fell. In the tables, a sign or arrow always comes with it |
| Blue and orange | The call was right or wrong |
| Yellow | It has not happened yet |

**Trade-offs**

| Choice | Gain | Cost |
|---|---|---|
| Small type and tight rows | Everything for the day fits on one laptop screen | It asks more of a first-time reader, so terms are under Definitions |
| Altair charts, which come with Streamlit | Real axes and hover values, and no drawing code of our own | Less control than hand-drawn SVG |
| An 80% price range instead of the model's typical miss | A chance that was [checked on past days](evaluation/price-range.md), shown even before a forecast is saved | The average miss now shows only under Evaluation, as MAE |
| The range comes before the call | The number that passed its test shows first, on a phone too | The call, which is close to a coin flip, moves right |
| The sortable Streamlit table for saved forecasts | Sorting, search and CSV download for free | Its look can't be changed much |
| On a phone, tables scroll sideways with the coin fixed | The range and call show first, and nothing is removed | Some columns need a swipe |
| The grey 95% ranges treat calls as independent | A simple check that readers know | Coins move together, so the true range is wider |

**What the earlier versions got wrong.** The first design bet on one clear headline
and lots of space. That is a good bet for a consumer app. For a research tool it
hid the numbers a reader would question first: how many calls, against what, and
could it be luck.

**Where things live**

| File | Job |
|---|---|
| `src/dashboard.py` | Data to words, tables and scores. No files, no Streamlit |
| `src/charts.py` | Data to charts. Axes, fonts and marks stay in here |
| `app.py` | Buttons and what goes where |
| `dashboard.css` | Spacing and type |

Every color is written once, in `COLORS` in `src/dashboard.py`. Streamlit reads its
own theme from `.streamlit/config.toml`, so the page and text colors are repeated
there, and a test fails if they stop matching.

The fonts are IBM Plex Sans and its condensed width (SIL Open Font License), stored
in `static/` so the app works offline.

## Daily use

The Forecast page shows one button at a time, the next step for the day.

1. **Get latest prices** after 18:00 Guatemala, the UTC midnight boundary.
   The first run needs internet access to Binance. A failed refresh preserves
   the last verified snapshot. Older data remains available for inspection.
2. **Make the forecast** for the current open target. Before 18:00
   the target closes this evening. After 18:00 refresh first for tomorrow's
   target. A repeat preserves the first issue time, values and validation.
   The horizon runs from actual issuance to the target close.
3. **Score finished forecasts** from earlier days. Data lists every
   call beside the actual close.
4. Open Evaluation. The [historical comparison](evaluation/results.md)
   and live scores answer different questions. A model may trail a benchmark.

The dashboard reads only local products. Refresh preserves Binance responses
as Bronze, validates 730 completed candles per pair as Silver and builds Gold
Parquet predictors. Generation fits standardized logistic and Ridge models.
SQLite preserves forecasts, validation reports and separate outcomes. Keep
the whole ignored `data/prototype/` directory to retain history across restarts.
Close the app before copying it for local backup.

### Without the buttons

```bash
python -m src.daily_run
```

This does steps 1 to 3: it gets prices, scores what has closed and saves the next
forecast. Schedule it a few minutes after 00:00 UTC, 18:00 in Guatemala. Running it
again the same day is safe, because the first saved forecast always stays. A missed
day stays missing: a forecast made after the close would not be a forecast.

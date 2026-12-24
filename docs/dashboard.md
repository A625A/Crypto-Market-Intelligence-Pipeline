# Dashboard design

**The bet, written first.** What matters most is seeing at a glance what the
model says about the next close, how unsure it is, and whether it has earned
any trust. Everything else can sit one click away.

**One color rule.** Yellow means it has not happened yet. The open day is one
yellow column that all three price lines run into, and open forecasts are
yellow in the track record. Up and down are written in words, not red and green.

| Choice | Gain | Cost |
|---|---|---|
| One button showing the next step | No guessing which of three to press | Downloading again on demand moves to Model check |
| The cone is the average miss from the 90-day replay | The forecast never looks more certain than it is | It is a typical miss, not a probability range. Bigger misses are normal |
| "Level" when direction is within 3 points or price error within 5% | A tiny gap is not reported as a win | The cutoffs are judgment calls, not a significance test |
| Hand-drawn SVG instead of Plotly | The lines can run into the shared column, with one less dependency | We own about 60 lines of drawing code and have no zoom |

**Where things live.** `src/dashboard.py` turns saved data into words and HTML.
It reads no files and knows nothing about Streamlit, so tests call it directly.
`app.py` handles buttons and page order. `dashboard.css` holds the look. The four
drawing colors are repeated in Python because images cannot read page styles.

The font is Familjen Grotesk (SIL Open Font License), stored in `static/` so
the app works offline.

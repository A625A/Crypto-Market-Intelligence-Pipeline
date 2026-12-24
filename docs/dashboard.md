# Dashboard design

**The bet, written first.** What matters most is seeing at a glance what the
model says about the next close, how unsure it is, and whether it has earned
any trust. Everything else can sit one click away.

**Each color has one meaning.** The open day is one yellow column that all
three price lines run into.

| Color | Means | Why |
|---|---|---|
| Green and red | The price rose or fell | The market convention people already know. An arrow or sign always comes with it, because red and green look alike to some readers |
| Blue and orange | The call was right or wrong | A bar can point down and still be a right call, so green and red would mislead here. Blue and orange stay far apart in color-blind simulations |
| Yellow | It has not happened yet | Stands out from everything already settled |
| Grey | The simple guess the model is compared with | Context stays quiet |

| Choice | Gain | Cost |
|---|---|---|
| One button showing the next step | No guessing which of three to press | Downloading again on demand moves to Model check |
| The cone is the average miss from the 90-day replay | The forecast never looks more certain than it is | It is a typical miss, not a probability range. Bigger misses are normal |
| "Level" when direction is within 3 points or price error within 5% | A tiny gap is not reported as a win | The cutoffs are judgment calls, not a significance test |
| Move size shows even before a forecast is made | The risk is visible as soon as prices are in | One more line in a small space |
| Hand-drawn SVG instead of Plotly | The lines can run into the shared column, with one less dependency | We own about 60 lines of drawing code and have no zoom |

**Where things live.** `src/dashboard.py` turns saved data into words and HTML.
It reads no files and knows nothing about Streamlit, so tests call it directly.
`app.py` handles buttons and page order. `dashboard.css` holds the look. The
drawing colors are repeated in Python because images cannot read page styles.

The font is Familjen Grotesk (SIL Open Font License), stored in `static/` so
the app works offline.

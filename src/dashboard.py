"""Turn saved forecasts into the words, tables and numbers the dashboard shows.

Every function takes plain data and returns text, HTML or a table. Nothing here
reads files, calls the network or knows about Streamlit. src/charts.py draws,
and app.py decides what goes where.
"""

from html import escape
from math import log, sqrt
from typing import NamedTuple
from zoneinfo import ZoneInfo

import pandas as pd

from src.market import DAY, SYMBOLS
from src.move_size import predict_move_size
from src.price_range import CHANCE, predict_price_range

LOCAL = ZoneInfo("America/Guatemala")
# Every color and what it means. The stylesheet and the charts both read this list.
COLORS = {
    "page": "#131415", "ink": "#d9dbde", "soft": "#92979e", "line": "#2a2d30",
    "up": "#5cc08d", "down": "#e0526f",      # The price rose or fell.
    "right": "#3987e5", "wrong": "#ee7733",  # The call was. Blue and orange suit color-blind readers.
    "open": "#e3b341",                       # Has not happened yet.
}
NAMES = {"BTCUSDT": "Bitcoin", "ETHUSDT": "Ethereum", "SOLUSDT": "Solana"}


class Step(NamedTuple):
    action: str | None  # "refresh", "issue", "evaluate" or None
    label: str
    why: str


def color_css():
    """The colors as CSS variables, so `up` here is `var(--up)` in the stylesheet."""
    return ":root {" + "; ".join(f"--{name}:{value}" for name, value in COLORS.items()) + "}"


# Words

def ticker(symbol):
    return symbol.removesuffix("USDT")


def price(value, like=None):
    """Drop the cents on large prices. `like` keeps a small gap in step with the price beside it."""
    return f"{value:,.0f}" if abs(like or value) >= 10_000 else f"{value:,.2f}"


def percent(value, digits=2):
    return f"{value:+.{digits}%}".replace("-", "\N{MINUS SIGN}")


def signed(value, digits=2):
    """A change, colored by its sign. The sign itself is always there too."""
    return f'<span class="{"up" if value > 0 else "down" if value < 0 else ""}">{percent(value, digits)}</span>'


def clock(value):
    return f"{pd.Timestamp(value).tz_convert(LOCAL):%H:%M}"


def duration(delta):
    hours, minutes = divmod(int(delta.total_seconds() // 60), 60)
    return f"{hours}h {minutes:02d}m"


def facts(pairs):
    """Label and value pairs on one line, such as the status bar."""
    return "".join(f"<span>{escape(label)} <b>{escape(str(value))}</b></span>" for label, value in pairs)


# What to do now

def next_step(meta, history, now):
    """The one action worth taking. Issuing comes before scoring because its window closes."""
    if meta is None:
        return Step("refresh", "Get prices", "No prices yet. Download two years of daily candles from Binance to start.")
    cutoff = pd.Timestamp(meta["cutoff"])
    if cutoff < now.normalize():
        return Step("refresh", "Get latest prices", f"The {cutoff:%d %b} close is in. These prices are out of date.")
    if not (history.cutoff == cutoff).any():
        return Step("issue", f"Save the {cutoff:%d %b} forecast", "Not forecast yet. Once saved, it can't be changed.")
    due = int(((history.status == "Pending") & (history.target_at <= cutoff)).sum())
    if due:
        return Step("evaluate", f"Score {due} forecast{'s' if due > 1 else ''}", "Closed days are waiting for a score.")
    return Step(None, "", f"The {cutoff:%d %b} forecast is saved and settles at {clock(cutoff + DAY)} Guatemala time.")


# Forecast table

def _chance(probability):
    """The chance of a rise, with a bar growing from 50% toward the side it favors."""
    reach = min(abs(probability - .5) / .1, 1) * 50  # The bar is full at 40% and 60%.
    side = "left" if probability > .5 else "right"
    return (f'{probability:.1%}<i class="lean"><i class="{"up" if probability > .5 else "down"}" '
            f'style="{side}:50%;width:{reach:.0f}%"></i></i>')


def _forecast_cells(forecast, price_range, move):
    expected_move = f"±{move.size:.1%} {move.label}" + (", bet less" if move.label == "high" else "")
    expected_range = f"{price(price_range.low)} to {price(price_range.high, like=price_range.low)}" if price_range else ""
    if forecast is None:
        return [expected_range, "None yet", "", "", "", expected_move]
    up = forecast.direction == "Up"
    return [expected_range, f'<span class="{"up" if up else "down"}">{"▲ Up" if up else "▼ Down"}</span>',
            _chance(forecast.probability_up), price(forecast.predicted_close), signed(forecast.expected_return), expected_move]


def _record_cells(calls):
    """Hit rate and newest result, from one coin's scored forecasts."""
    if calls.empty:
        return ["", ""]
    last = calls.loc[calls.cutoff.idxmax()]
    verdict = "right" if last.correct else "wrong"
    return [f"{calls.correct.mean():.0%} of {len(calls)}",
            f'<span class="{verdict}">{verdict.capitalize()}</span> {percent(last.actual_return)}']


def forecast_table(frame, history, batch):
    """One row per coin: where it is, where the model thinks it closes next, and how it has done."""
    cutoff = frame.open_time.max() + DAY
    forecasts = {row.symbol: row for row in batch.itertuples()}
    scored = history[history.status == "Evaluated"]
    groups = [("", 2, ""), (f"Forecast for the {cutoff:%a %d %b} close", 6, "open"), ("Market", 4, ""), ("Record", 2, "")]
    columns = ["Coin", "Last", f"{CHANCE:.0%} range", "Call", "P(up)", "Close", "Return", "Expected move",
               "1d", "7d", "30d", "Vol 30d, yr", "Hit rate", "Last call"]
    rows = ""
    for symbol in SYMBOLS:
        coin = frame[frame.symbol == symbol]
        closes = coin.close.to_numpy()
        changes = [signed(closes[-1] / closes[-1 - days] - 1) for days in (1, 7, 30)]
        volatility = coin.return_1d.tail(30).std() * sqrt(365)
        cells = [f"<b>{price(closes[-1])}</b>",
                 *_forecast_cells(forecasts.get(symbol), predict_price_range(frame, symbol), predict_move_size(frame, symbol)),
                 *changes, f"{volatility:.0%}", *_record_cells(scored[scored.symbol == symbol])]
        rows += (f'<tr><th scope="row"><b>{ticker(symbol)}</b> <span class="wide">{NAMES[symbol]}</span></th>'
                 + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
    top = "".join(f'<th colspan="{span}" class="{css}"><span>{text}</span></th>' for text, span, css in groups)
    head = "".join(f'<th scope="col">{column}</th>' for column in columns)
    return (f'<div class="scroll"><table class="grid"><thead><tr class="groups">{top}</tr><tr>{head}</tr></thead>'
            f"<tbody>{rows}</tbody></table></div>")


def disagreements(batch):
    """The two models are fitted apart, so one can say up while the other says down."""
    split = batch[(batch.direction == "Up") != (batch.expected_return > 0)]
    if split.empty:
        return ""
    return f"{', '.join(map(ticker, split.symbol))}: the direction model and the price model disagree."


# Evaluation

def hit_range(rate, n):
    """95% Wilson interval for a hit rate, as text."""
    z = 1.96
    center = (rate + z * z / (2 * n)) / (1 + z * z / n)
    half = z * sqrt(rate * (1 - rate) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return f"{center - half:.0%} to {center + half:.0%}"


def live_benchmarks(evaluated):
    """What simple guesses would have scored on the same live days, in the replay report's shape."""
    ups = (evaluated.actual_return > 0).mean()
    size = evaluated.actual_return
    return [dict(model="Same call every day", n=len(evaluated), accuracy=max(ups, 1 - ups)),
            dict(model="50% probability", n=len(evaluated), brier=.25, log_loss=log(2)),
            dict(model="Zero return", n=len(evaluated), mae=size.abs().mean(), rmse=(size ** 2).mean() ** .5)]


def score_table(sections):
    """Scores for each (title, rows) pair, with the simple guesses under the model they test."""
    def cell(value, spec):
        return "" if value is None or pd.isna(value) else format(value, spec)

    body = ""
    for title, scores in sections:
        body += f'<tr class="section"><th colspan="8">{escape(title)}</th></tr>'
        for i, s in enumerate(scores):
            rate = s.get("accuracy")
            cells = [s["n"], cell(rate, ".1%"), hit_range(rate, s["n"]) if i == 0 else "",
                     cell(s.get("brier"), ".4f"), cell(s.get("log_loss"), ".4f"),
                     cell(s.get("mae"), ".2%"), cell(s.get("rmse"), ".2%")]
            body += (f'<tr class="{"model" if i == 0 else ""}"><th scope="row">{escape(s["model"])}</th>'
                     + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    head = "".join(f'<th scope="col">{c}</th>' for c in
                   ["Method", "Calls", "Hit rate", "95% range", "Brier", "Log loss", "MAE", "RMSE"])
    return f'<div class="scroll"><table class="grid"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def ledger_table(history):
    """Every saved forecast with readable column names, newest first."""
    call = history.correct.map({1: "Right", 0: "Wrong"}).fillna("Open")
    return pd.DataFrame({
        "Date": history.cutoff.dt.date, "Coin": history.symbol.map(ticker),
        "Said": history.direction.map({"Up": "Up"}).fillna("Down"), "P(up)": history.probability_up * 100,
        "Result": call, "Forecast return": history.expected_return * 100, "Actual return": history.actual_return * 100,
        "Forecast close": history.predicted_close, "Actual close": history.actual_close,
        "Brier": history.brier, "Saved at (UTC)": history.issued_at.dt.strftime("%Y-%m-%d %H:%M"),
    })

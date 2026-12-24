"""Turn saved forecasts into the words and pictures the dashboard shows.

Every function takes plain data and returns text or HTML. Nothing here reads
files, calls the network or knows about Streamlit, so each view can be tested
by calling it. app.py decides when to show what.
"""

from base64 import b64encode
from html import escape
from typing import NamedTuple
from zoneinfo import ZoneInfo

import pandas as pd

from src.market import DAY, SYMBOLS
from src.move_size import predict_move_size

LOCAL = ZoneInfo("America/Guatemala")
# Each color has one meaning. Same values as dashboard.css.
INK, AXIS = "#14213d", "#8c96a8"
UP, DOWN = "#006b40", "#b3261e"
RIGHT, WRONG = "#2a78d6", "#eb6834"  # Blue and orange stay apart for color-blind readers.
OPEN, CONE = "#ffdf7e", "#f2b632"
NAMES = {"BTCUSDT": "Bitcoin", "ETHUSDT": "Ethereum", "SOLUSDT": "Solana"}


class Step(NamedTuple):
    action: str | None  # "refresh", "issue", "evaluate" or None
    label: str
    why: str


class Mark(NamedTuple):
    """A table cell with a color: "right", "wrong" or "open"."""
    css: str
    text: str


# Words

def name(symbol):
    return NAMES.get(symbol, symbol.removesuffix("USDT"))


def price(value, like=None):
    """Drop the cents on large prices. `like` keeps a small gap in step with the price beside it."""
    return f"{value:,.0f}" if abs(like or value) >= 10_000 else f"{value:,.2f}"


def percent(value, digits=1):
    return f"{value:+.{digits}%}".replace("-", "\N{MINUS SIGN}")


def direction(up, text):
    """Color a rise or fall, with an arrow so the color is never the only clue."""
    return f'<span class="{"up" if up else "down"}">{"▲" if up else "▼"} {text}</span>'


def day(value):
    """A UTC candle's date. It closes at 6 PM in Guatemala on that same date."""
    return f"{value:%A} {value.day} {value:%B}"


def short_day(value):
    return f"{value:%a} {value.day} {value:%b}"


def clock(value):
    local = pd.Timestamp(value).tz_convert(LOCAL)
    return f"{local:%I:%M %p}".lstrip("0")


def duration(delta):
    minutes = int(delta.total_seconds() // 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes}m" if hours else f"{minutes} min" if minutes else "under a minute"


def _listed(words):
    return " and ".join([", ".join(words[:-1]), words[-1]] if len(words) > 1 else words)


def headline(batch, cutoff, now):
    if now >= cutoff + DAY:
        return f"{cutoff:%A} has closed."
    if batch.empty:
        return f"No forecast yet for {cutoff:%A}\N{RIGHT SINGLE QUOTATION MARK}s close."
    calls = batch.set_index("symbol").direction
    sentences = []
    for call, word in [("Up", "up"), ("Non-up", "down")]:
        coins = [name(s) for s in SYMBOLS if calls.get(s) == call]
        if len(coins) == len(SYMBOLS):
            return f"All three lean {word}."
        if coins:
            sentences.append(f"{_listed(coins)} {'leans' if len(coins) == 1 else 'lean'} {word}.")
    return "\n".join(sentences)


def last_result(history):
    """How the newest scored day went, in one sentence. Empty until something is scored."""
    scored = history[history.status == "Evaluated"]
    if scored.empty:
        return ""
    newest = scored[scored.target_at == scored.target_at.max()].set_index("symbol").correct
    parts = [f"{word} on {_listed([name(s) for s in SYMBOLS if newest.get(s) == correct])}"
             for word, correct in [("right", 1), ("wrong", 0)] if (newest == correct).any()]
    return f"Last result, {day(scored.target_at.max() - DAY)}: {' and '.join(parts)}."


# What to do now

def next_step(meta, history, now):
    """The one action worth taking. Issuing comes before scoring because its window closes."""
    if meta is None:
        return Step("refresh", "Get prices",
                    "First, download two years of daily prices from Binance. Then the model makes a "
                    "forecast, and you come back after the close to see if it was right.")
    cutoff = pd.Timestamp(meta["cutoff"])
    if cutoff < now.normalize():
        return Step("refresh", "Get latest prices", "Get the latest prices to catch up.")
    if not (history.cutoff == cutoff).any():
        return Step("issue", f"Make {cutoff:%A}\N{RIGHT SINGLE QUOTATION MARK}s forecast",
                    "Once saved, it can\N{RIGHT SINGLE QUOTATION MARK}t be changed.")
    due = int(((history.status == "Pending") & (history.target_at <= cutoff)).sum())
    if due:
        return Step("evaluate", f"Score {due} finished forecast{'s' if due > 1 else ''}",
                    "Compares what the model said with what happened.")
    return Step(None, "", f"Saved. Come back after {clock(cutoff + DAY)} to see how it did.")


# Forecast board

def _drawing(marks):
    """Stretch a 100 by 100 drawing over its box. st.html removes inline SVG, but keeps images."""
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" preserveAspectRatio="none">'
           f"<style>line,polyline{{vector-effect:non-scaling-stroke;fill:none}}</style>{marks}</svg>")
    return f'<img class="drawing" alt="" src="data:image/svg+xml;base64,{b64encode(svg.encode()).decode()}">'


def _hover(tips):
    return '<div class="days">' + "".join(f'<i data-tip="{escape(t)}"></i>' for t in tips) + "</div>"


def _coin_row(series, forecast, typical_miss, move):
    closes = series.close.tolist()
    last = closes[-1]
    shown = closes[:]
    if forecast is not None:
        miss = typical_miss * forecast.reference_close
        shown += [forecast.predicted_close - miss, forecast.predicted_close + miss]
    low, high = min(shown), max(shown)
    margin = (high - low) * 0.25 or 1  # Room for the highest and lowest labels.

    def y(value):
        return 100 * (high + margin - value) / (high - low + 2 * margin)

    def x(i):
        return 100 * i / max(len(closes) - 1, 1)

    points = " ".join(f"{x(i):.2f},{y(v):.2f}" for i, v in enumerate(closes))
    labels = "".join(
        f'<span class="peak {kind}" style="left:clamp(28px,{x(closes.index(v)):.1f}%,calc(100% - 28px));top:{y(v):.1f}%">'
        f"{price(v)}</span>" for kind, v in [("high", max(closes)), ("low", min(closes))])
    change = last / closes[0] - 1
    line = f'<polyline points="{points}" stroke="{UP if change > 0 else DOWN}" stroke-width="2" stroke-linejoin="round"/>'
    tips = [f"{short_day(t)}   {price(v)}" for t, v in zip(series.open_time, closes)]
    row = f"""<div class="coin"><b>{escape(name(series.symbol.iloc[0]))}</b>
        <span class="last">{price(last)}</span>
        {direction(change > 0, f"{percent(change)} in {len(closes)}d")}</div>
        <div class="plot">{_drawing(line)}
        {labels}{_hover(tips)}</div>"""
    expected_move = f"{move.label.capitalize()} move, ±{move.size:.1%}"
    if move.label == "high":
        expected_move += ", bet&nbsp;less"  # Keeps the advice on one line on a phone.
    if forecast is None:
        return row + f'<div class="zone"></div><div class="read">Not forecast yet<br>{expected_move}</div>'

    f = forecast
    up = f.direction == "Up"
    chance = f.probability_up if up else 1 - f.probability_up
    conflict = "<br>Its price model disagrees" if up != (f.expected_return > 0) else ""
    start, end = y(last), y(f.predicted_close)
    cone = (f'<polygon fill="{CONE}" points="0,{start:.2f} 88,{y(f.predicted_close + miss):.2f} '
            f'88,{y(f.predicted_close - miss):.2f}"/>'
            f'<line x1="0" y1="{start:.2f}" x2="88" y2="{end:.2f}" stroke="{INK}" stroke-width="2"/>')
    return row + f"""<div class="zone">{_drawing(cone)}
        <span class="dot" style="left:88%;top:{end:.2f}%"></span></div>
        <div class="read"><b>{price(f.predicted_close)}</b>give or take {price(miss, like=f.predicted_close)}<br>
        {direction(up, f"{chance:.0%} chance {'up' if up else 'down'}")}{conflict}<br>{expected_move}</div>"""


def forecast_board(frame, batch, typical_miss, days):
    """Each coin's recent closes, running into one yellow column for the day still open."""
    forecasts = {row.symbol: row for row in batch.itertuples()}
    cutoff = frame.open_time.max() + DAY
    rows = [_coin_row(frame[frame.symbol == s].tail(days), forecasts.get(s), typical_miss.get(s, 0),
                      predict_move_size(frame, s)) for s in SYMBOLS]
    first = frame[frame.symbol == SYMBOLS[0]].tail(days).open_time.iloc[0]
    start = short_day(first) if days < 365 else f"{first.day} {first:%b %Y}"
    return f"""<div class="board" role="group" aria-label="Recent closes and the next forecast, in USDT">
        <div class="when">{day(cutoff)}<small>{clock(cutoff + DAY)} close</small></div>{''.join(rows)}
        <div class="dates"><span>{start}</span><span>{short_day(cutoff - DAY)}</span></div></div>"""


def table(columns, rows, more=None, words=1):
    """An HTML table. The first `words` columns hold text and the rest hold numbers.

    A cell is a value, or a `Mark` to give it a color. `more` folds the table behind that label.
    """
    def cell(tag, i, value):
        css = "word " * (i < words) + (value.css if isinstance(value, Mark) else "")
        text = value.text if isinstance(value, Mark) else value
        return f'<{tag} class="{css}">{escape(str(text))}</{tag[:2]}>'

    head = "".join(cell('th scope="col"', i, c) for i, c in enumerate(columns))
    body = "".join("<tr>" + "".join(cell("td", i, c) for i, c in enumerate(row)) + "</tr>" for row in rows)
    html = f'<div class="scroll"><table class="numbers"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'
    return f'<details class="more"><summary>{escape(more)}</summary>{html}</details>' if more else html


def forecast_table(batch):
    return table(
        ["Coin", "Last close", "Forecast close", "Expected change", "Chance of up"],
        [[name(f.symbol), f"{f.reference_close:,.2f}", f"{f.predicted_close:,.2f}",
          percent(f.expected_return, 2), f"{f.probability_up:.1%}"] for f in batch.itertuples()],
        more="Exact numbers")


# Track record

def track_record(history):
    """One bar per day. Its height is the real move, its color says if the call was right."""
    days = pd.date_range(history.target_at.min() - DAY, history.target_at.max() - DAY)
    largest = history.actual_return.abs().max()
    scale = 46 / largest if largest > 0 else 0
    width = 100 / len(days)
    html = ""
    for symbol in [s for s in SYMBOLS if (history.symbol == s).any()]:
        rows = history[history.symbol == symbol]
        by_day = {row.target_at - DAY: row for row in rows.itertuples()}
        bars, tips = "", []
        for i, date in enumerate(days):
            row = by_day.get(date)
            if row is None:
                tips.append(f"{short_day(date)}   no forecast")
                continue
            said = "up" if row.direction == "Up" else "down"
            left = f'x="{(i + .1) * width:.3f}" width="{.8 * width:.3f}"'
            if row.status == "Pending":
                bars += f'<rect fill="{OPEN}" {left} y="0" height="100"/>'
                tips.append(f"{short_day(date)}   said {said}, waiting")
                continue
            height = max(abs(row.actual_return) * scale, 1)
            top = 50 - height if row.actual_return > 0 else 50
            bars += f'<rect fill="{RIGHT if row.correct else WRONG}" {left} y="{top:.2f}" height="{height:.2f}"/>'
            tips.append(f"{short_day(date)}   said {said}, moved {percent(row.actual_return)}")
        scored = rows.correct.dropna()
        bars += f'<line x1="0" x2="100" y1="50" y2="50" stroke="{AXIS}"/>'
        html += f"""<div class="coin"><b>{escape(name(symbol))}</b>
            <span class="move">{int(scored.sum())} of {len(scored)} right</span></div>
            <div class="moves">{_drawing(bars)}{_hover(tips)}</div>"""
    note = f"Tallest bar is a {largest:.1%} move" if largest > 0 else ""
    return f"""<p class="key"><span style="--swatch:var(--right)">Right call</span>
        <span style="--swatch:var(--wrong)">Wrong call</span><span style="--swatch:var(--open)">Still open</span>{note}</p>
        <div class="record">{html}<div class="dates"><span>{short_day(days[0])}</span>
        <span>{short_day(days[-1])}</span></div></div>"""


def _outcome(row, text):
    return Mark("open" if row.status == "Pending" else "right" if row.correct else "wrong", text)


def day_table(history, days):
    """The newest days, one row each: was every call right, and how far did the price move?"""
    symbols = [s for s in SYMBOLS if (history.symbol == s).any()]
    rows = []
    for target, batch in list(history.groupby("target_at"))[:-days - 1:-1]:
        by_symbol = {r.symbol: r for r in batch.itertuples()}
        rows.append([short_day(target - DAY)] + [
            "" if r is None else _outcome(r, "Open" if r.status == "Pending" else percent(r.actual_return))
            for r in map(by_symbol.get, symbols)])
    return table(["Day", *map(name, symbols)], rows)


def history_table(history, more=None):
    rows = []
    for r in history.itertuples():
        waiting = r.status == "Pending"
        rows.append([
            short_day(r.target_at - DAY), name(r.symbol), "Up" if r.direction == "Up" else "Down",
            _outcome(r, "Open" if waiting else "Right" if r.correct else "Wrong"),
            "" if waiting else percent(r.actual_return), price(r.predicted_close),
            "" if waiting else price(r.actual_close),
            "" if waiting else price(r.price_error, like=r.actual_close)])
    return table(["Day", "Coin", "Said", "Call", "Moved", "Forecast", "Close", "Off by"], rows, more, words=4)


# Model against a simple guess

def replay_scores(scores):
    """Pick the four numbers that matter out of a saved validation report."""
    model, frequency, coin, zero = scores
    return dict(right=model["accuracy"], guess_right=max(frequency["accuracy"], coin["accuracy"]),
                miss=model["mae"], guess_miss=zero["mae"])


def live_scores(evaluated):
    ups = (evaluated.actual_return > 0).mean()
    return dict(right=evaluated.correct.mean(), guess_right=max(ups, 1 - ups),
                miss=evaluated.return_error.mean(), guess_miss=evaluated.actual_return.abs().mean())


def verdict(s):
    """Say which side is ahead, and call small gaps level so a hair's width never reads as a win."""
    def standing(gain, margin):
        return "ahead" if gain > margin else "behind" if gain < -margin else "level"

    direction = standing(s["right"] - s["guess_right"], 0.03)
    size = standing(1 - s["miss"] / s["guess_miss"] if s["guess_miss"] else 0, 0.05)
    if direction == size:
        return f"Against a simple guess, {size} on direction and price."
    return f"Against a simple guess, {direction} on direction and {size} on price."


def versus(s):
    def bars(title, rows, full, digits):
        items = "".join(
            f'<dt>{label}</dt><div class="bar {css}"><i style="width:{100 * v / full:.1f}%"></i></div>'
            f"<dd>{v:.{digits}%}</dd>" for label, css, v in rows)
        return f"<div><h4>{title}</h4><dl>{items}</dl></div>"

    widest = max(s["miss"], s["guess_miss"]) or 1
    return '<div class="versus">' + bars(
        "Days it called right, higher is better",
        [("Model", "model", s["right"]), ("Same call every day", "", s["guess_right"])], 1, 1,
    ) + bars(
        "Average miss on price, lower is better",
        [("Model", "model", s["miss"]), ("Say nothing changes", "", s["guess_miss"])], widest, 2,
    ) + "</div>"

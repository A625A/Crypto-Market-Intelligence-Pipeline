"""Draw the dashboard's charts. Each function takes plain data and returns an Altair chart.

Color meanings come from src/dashboard.py. Everything about axes, fonts and
marks stays in here.
"""

import altair as alt
import pandas as pd

from src.dashboard import COLORS
from src.market import DAY

FONT = "IBM Plex Sans Condensed, sans-serif"
AXIS_WIDTH = 48  # Fixed, so the candles and the calls below them line up day by day.
CALL_COLORS = alt.Scale(domain=["Right", "Wrong"], range=[COLORS["right"], COLORS["wrong"]])


def _finish(height, *layers):
    return alt.layer(*layers).properties(height=height, width="container").configure(
        font=FONT, background=COLORS["page"], padding={"left": 2, "right": 0, "top": 6, "bottom": 2},
    ).configure_axis(
        labelColor=COLORS["soft"], titleColor=COLORS["soft"], gridColor=COLORS["line"],
        labelFontSize=12, titleFontSize=12, titleFontWeight="normal", domain=False, ticks=False, labelPadding=6,
    ).configure_view(stroke=None)


def _days(times):
    """Drop the time zone, because Vega would move UTC days into the reader's zone."""
    return times.dt.tz_localize(None)


def _date_axis(first, last):
    ends = [alt.DateTime(year=t.year, month=t.month, date=t.day, hours=t.hour)
            for t in (first - DAY / 2, last + DAY / 2)]
    return alt.X("day:T", scale=alt.Scale(domain=ends),
                 axis=alt.Axis(format="%d %b", tickCount=5, title=None, grid=False, labelOverlap=True))


def _side_axis(format, ticks):
    return alt.Axis(orient="right", format=format, title=None, tickCount=ticks,
                    minExtent=AXIS_WIDTH, maxExtent=AXIS_WIDTH)


def _day_tip(title="Day"):
    return alt.Tooltip("day:T", title=title, format="%a %d %b %Y")


def _bar_width(days):
    return max(1, round(230 / days))


def _level(value, dash=()):
    """A thin horizontal line, such as zero or an even chance."""
    return alt.Chart(pd.DataFrame({"level": [value]})).mark_rule(
        color=COLORS["soft"], strokeWidth=1, strokeDash=list(dash)).encode(y="level:Q")


# Forecast page

def price_chart(candles, forecast, price_range):
    """Daily candles, then the open day's price range and the forecast close on it."""
    days = candles.assign(day=_days(candles.open_time))[["day", "open", "high", "low", "close"]]
    target = days.day.max() + DAY
    x = _date_axis(days.day.min(), target)
    scale = alt.Scale(zero=False, nice=False, padding=8)
    axis = _side_axis(",.0f" if days.close.iloc[-1] >= 1000 else ",.1f", 5)
    tips = [_day_tip()] + [alt.Tooltip(f"{c}:Q", title=c.capitalize(), format=",.2f")
                           for c in ("open", "high", "low", "close")]
    color = alt.condition("datum.close >= datum.open", alt.value(COLORS["up"]), alt.value(COLORS["down"]))
    candle = alt.Chart(days).encode(x=x, color=color, tooltip=tips)
    layers = [
        candle.mark_rule(strokeWidth=1).encode(y=alt.Y("low:Q", scale=scale, axis=axis), y2="high:Q"),
        candle.mark_bar(width=_bar_width(len(days))).encode(y=alt.Y("open:Q", scale=scale), y2="close:Q"),
        _level(days.close.iloc[-1], dash=(2, 3)),
    ]
    if price_range is not None:
        tips = [_day_tip("Range for"), alt.Tooltip("low:Q", title="Low", format=",.2f"),
                alt.Tooltip("high:Q", title="High", format=",.2f"),
                alt.Tooltip("chance:Q", title="Chance inside", format=".0%")]
        ahead = pd.DataFrame([dict(day=target, low=price_range.low, high=price_range.high, chance=price_range.chance)])
        layers.append(alt.Chart(ahead).mark_rule(strokeWidth=2, color=COLORS["open"]).encode(
            x=x, y=alt.Y("low:Q", scale=scale), y2="high:Q", tooltip=tips))
    if forecast is not None:
        tips = [_day_tip("Forecast for"), alt.Tooltip("close:Q", title="Close", format=",.2f")]
        ahead = pd.DataFrame([dict(day=target, close=forecast.predicted_close)])
        layers.append(alt.Chart(ahead).mark_point(filled=True, size=50, opacity=1, color=COLORS["open"]).encode(
            x=x, y=alt.Y("close:Q", scale=scale), tooltip=tips))
    return _finish(320, *layers)


def call_chart(calls, first, last):
    """Under the candles: each day's real return, colored by whether the call was right."""
    scored = calls[calls.status == "Evaluated"]
    days = scored.assign(day=_days(scored.cutoff), call=scored.correct.map({1: "Right", 0: "Wrong"}))
    days = days[scored.cutoff >= first][["day", "call", "probability_up", "actual_return"]]
    reach = days.actual_return.abs().max() if len(days) else .05
    scale = alt.Scale(domain=[-reach, reach], nice=False)
    bars = alt.Chart(days).mark_bar(width=_bar_width((last - first).days)).encode(
        x=_date_axis(first, last), y=alt.Y("actual_return:Q", scale=scale, axis=_side_axis(".0%", 4)),
        color=alt.Color("call:N", legend=None, scale=CALL_COLORS),
        tooltip=[_day_tip(), alt.Tooltip("call:N", title="Call"),
                 alt.Tooltip("probability_up:Q", title="P(up)", format=".1%"),
                 alt.Tooltip("actual_return:Q", title="Actual return", format="+.2%")])
    return _finish(100, bars, _level(0))


# Evaluation page

def rolling_hit_rate(evaluated, window=30):
    """Share of right calls over the last `window` forecast days, and the range chance alone gives."""
    daily = evaluated.groupby("cutoff").correct.agg(["sum", "count"]).rolling(window, min_periods=10).sum().dropna()
    rate = daily["sum"] / daily["count"]
    spread = 1.96 * (.25 / daily["count"]) ** .5
    data = pd.DataFrame(dict(rate=rate, low=.5 - spread, high=.5 + spread)).reset_index()
    data["day"] = _days(data.cutoff)
    base = alt.Chart(data).encode(x=alt.X("day:T", axis=alt.Axis(format="%d %b", tickCount=5, title=None, grid=False)))
    y = alt.Scale(domain=[.3, .7], clamp=True)
    band = base.mark_area(color=COLORS["soft"], opacity=.16).encode(
        y=alt.Y("low:Q", scale=y, axis=alt.Axis(format=".0%", title=None, tickCount=5)), y2="high:Q")
    line = base.mark_line(color=COLORS["ink"], strokeWidth=1.5).encode(
        y=alt.Y("rate:Q", scale=y), tooltip=[_day_tip("Up to"), alt.Tooltip("rate:Q", title="Hit rate", format=".1%")])
    return _finish(260, band, _level(.5), line)


def skill_chart(evaluated):
    """Running total of how much better the probabilities scored than always saying 50%."""
    gain = (.25 - evaluated.brier).groupby(evaluated.cutoff).sum().cumsum().rename("gain").reset_index()
    gain["day"] = _days(gain.cutoff)
    line = alt.Chart(gain).mark_line(color=COLORS["ink"], strokeWidth=1.5).encode(
        x=alt.X("day:T", axis=alt.Axis(format="%d %b", tickCount=5, title=None, grid=False)),
        y=alt.Y("gain:Q", axis=alt.Axis(format="+.2f", title=None, tickCount=5)),
        tooltip=[_day_tip("Up to"), alt.Tooltip("gain:Q", title="Total gain", format="+.3f")])
    return _finish(260, _level(0), line)


def reliability_chart(evaluated):
    """When the model says 55%, does the price rise 55% of the time? On the diagonal, yes."""
    step = .05
    bins = evaluated.assign(rose=evaluated.actual_return > 0, bin=(evaluated.probability_up // step) * step)
    data = bins.groupby("bin").agg(said=("probability_up", "mean"), rose=("rose", "mean"), n=("rose", "size")).reset_index()
    x = alt.Scale(domain=[min(.4, data.said.min() - .02), max(.6, data.said.max() + .02)], nice=False)
    y = alt.Scale(domain=[0, 1])
    ends = pd.DataFrame({"said": x.domain, "rose": x.domain})
    diagonal = alt.Chart(ends).mark_line(color=COLORS["soft"], strokeWidth=1, strokeDash=[2, 3]).encode(
        x=alt.X("said:Q", scale=x, axis=alt.Axis(format=".0%", title="Said", tickCount=5, grid=False)),
        y=alt.Y("rose:Q", scale=y, axis=alt.Axis(format=".0%", title="Rose", tickCount=5)))
    points = alt.Chart(data).encode(
        x=alt.X("said:Q", scale=x), y=alt.Y("rose:Q", scale=y),
        tooltip=[alt.Tooltip("said:Q", title="Said", format=".1%"), alt.Tooltip("rose:Q", title="Rose", format=".1%"),
                 alt.Tooltip("n:Q", title="Calls")])
    dots = points.mark_point(filled=True, color=COLORS["ink"], opacity=1).encode(
        size=alt.Size("n:Q", legend=None, scale=alt.Scale(range=[30, 260])))
    counts = points.mark_text(color=COLORS["soft"], dy=-14, fontSize=12).encode(text="n:Q")
    return _finish(260, diagonal, dots, counts)

"""Local research dashboard. Reading a view never trains, issues or evaluates."""

import logging
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

from src import dashboard as ui
from src import ledger, market

logger = logging.getLogger(__name__)
RECENT = 14  # Days of history shown before the full list, which starts folded.
ACTIONS = {
    "refresh": (market.refresh, "Checking closed days for all three coins…"),
    "issue": (ledger.issue, "Testing on past prices, then fitting the model…"),
    "evaluate": (ledger.evaluate, "Scoring…"),
}


READING_GUIDE = """<details class="more"><summary>How to read this page</summary><dl class="terms">
<dt>Yellow</dt><dd>The day that has not closed yet.</dd>
<dt>Green or red line</dt><dd>The price rose or fell over the days shown.</dd>
<dt>Give or take</dt><dd>How far off the model was on average, tested on 90 past days. Bigger misses are normal.</dd>
<dt>Chance up or down</dt><dd>What the model leans toward. Near 50% is close to a coin flip. Down includes no change.</dd>
<dt>Low, mid or high move</dt><dd>How far the price may go, up or down, compared with that coin’s own past year.
High means more risk, so bet less, on paper only.</dd></dl></details>
<p class="note">Closing prices from Binance, in USDT. Times are in Guatemala. This is research, not trading advice.</p>"""


def utc_now():
    return pd.Timestamp.now(tz="UTC")


def heading(title, lede=""):
    st.html(f'<h2 class="headline">{title}</h2>' + (f'<p class="lede">{lede}</p>' if lede else ""))


def coin_picker(label, place=st):
    """Buttons for all coins or one. Returns "All" or a symbol."""
    return place.segmented_control(label, ["All", *market.SYMBOLS], default="All", required=True,
                                   format_func=lambda s: "All coins" if s == "All" else ui.name(s),
                                   label_visibility="collapsed")


def run(action):
    work, message = ACTIONS[action]
    try:
        with st.spinner(message):
            result = work()
    except requests.RequestException:
        logger.exception("event=action_failed action=%s", action)
        st.error("Couldn't get prices from Binance, so nothing was changed. "
                 "Check your connection and try again in a minute.")
        return
    except Exception as exc:
        logger.exception("event=action_failed action=%s", action)
        st.error(f"That didn't work, and nothing saved was changed. {exc}")
        return
    if action == "evaluate" and not result:
        st.warning("Those forecasts can't be scored from this download. Try getting prices again from Model check.")
        return
    st.rerun()


@st.fragment(run_every="60s")
def countdown(meta, history, shown):
    """Keep the clock current, and redraw the page when a new day makes another step due."""
    now = utc_now()
    if ui.next_step(meta, history, now) != shown:
        st.rerun()
    if meta:
        cutoff = pd.Timestamp(meta["cutoff"])
        left = cutoff + market.DAY - now
        timing = f"{ui.day(cutoff)}. Closes in {ui.duration(left)}. " if left > pd.Timedelta(0) else ""
        st.html(f'<p class="lede tight">{timing}{shown.why}<b>{ui.last_result(history)}</b></p>')
    else:
        st.html(f'<p class="lede tight">{shown.why}</p>')


def forecast_view(meta, frame, history):
    step = ui.next_step(meta, history, utc_now())
    if meta:
        cutoff = pd.Timestamp(meta["cutoff"])
        batch = history[history.cutoff == cutoff]
        heading(ui.headline(batch, cutoff, utc_now()))
    else:
        heading("Start by getting prices.")
    countdown(meta, history, step)
    if step.action and st.button(step.label, type="primary"):
        run(step.action)
    if not meta:
        return

    days = st.segmented_control("History", [30, 90, 365], default=90, required=True, key="range",
                                format_func=lambda n: f"{n} days", label_visibility="collapsed")
    report = ledger.latest_report() if not batch.empty else None
    # Replay error per coin, so the cone shows how far off this model tends to be.
    miss = {s: scores[0]["mae"] for s, scores in report["by_symbol"].items()} if report else {}
    st.html(ui.forecast_board(frame, batch, miss, days))
    if not batch.empty:
        st.html(ui.forecast_table(batch))
        closes = frame[frame.open_time == cutoff - market.DAY].set_index("symbol").close
        if (batch.reference_close != batch.symbol.map(closes)).any():
            st.warning("Binance has since revised a closing price. Saved forecasts keep the original.")
    st.html(READING_GUIDE)


def record_view(history):
    if history.empty:
        heading("No forecasts yet.", "Each one you save will show up here, along with what really happened.")
        return
    title = st.empty()
    filters = st.container(horizontal=True)
    symbol = coin_picker("Coin", filters)
    span = filters.segmented_control("Period", ["30 days", "90 days", "All time"], default="90 days",
                                   required=True, label_visibility="collapsed")
    shown = history if symbol == "All" else history[history.symbol == symbol]
    if span != "All time":
        shown = shown[shown.cutoff > history.cutoff.max() - pd.Timedelta(span)]
    scored = shown[shown.status == "Evaluated"]
    with title.container():
        if scored.empty:
            heading("Nothing scored yet.", "The first result arrives after the day closes.")
        else:
            s = ui.live_scores(scored)
            heading(f"{int(scored.correct.sum())} of {len(scored)} calls right.",
                    f"That is {s['right']:.0%}. Making the same call every day would have got "
                    f"{s['guess_right']:.0%}. Price forecasts were off by {s['miss']:.1%} on average.")
    st.html(ui.track_record(shown))
    st.html('<p class="note"><span class="right">Right call</span> <span class="wrong">Wrong call</span> '
            "The number is how far the price moved that day.</p>" + ui.day_table(shown, RECENT))
    st.html(ui.history_table(shown, more=f"All {len(shown)} forecasts with prices"))
    st.download_button("Download as CSV", shown.to_csv(index=False), "forecast-history.csv", "text/csv")


def scores_table(scores):
    def cell(value, spec):
        return "" if value is None or pd.isna(value) else format(value, spec)

    st.html(ui.table(
        ["Method", "Forecasts", "Right", "Brier", "Log loss", "Average miss", "RMSE"],
        [[s["model"], s["n"], cell(s["accuracy"], ".1%"), cell(s["brier"], ".4f"),
          cell(s["log_loss"], ".4f"), cell(s["mae"], ".2%"), cell(s["rmse"], ".2%")] for s in scores],
        more="All scores"))


def replay_section(report, history):
    title = st.empty()
    symbol = coin_picker("Tested on")
    scores = report["metrics"] if symbol == "All" else report["by_symbol"][symbol]
    summary = ui.replay_scores(scores)
    with title.container():
        heading(ui.verdict(summary), "The model was tested on 90 past days it had not seen. "
                "That is a short test, so a small gap can be luck.")
    st.html(ui.versus(summary))
    scores_table(scores)

    evaluated = history[(history.status == "Evaluated") & ((symbol == "All") | (history.symbol == symbol))]
    st.html('<h3 class="section">Forecasts saved before the close</h3>')
    if evaluated.empty:
        st.html('<p class="lede tight">None scored yet. This is the fairer test, because nobody knew the answer.</p>')
        return
    live = ui.live_scores(evaluated)
    st.html(f'<p class="lede tight">{ui.verdict(live)} {len(evaluated)} scored so far.</p>' + ui.versus(live))
    scores_table(ledger.prospective_scores(evaluated))


def price_section(meta, frame):
    st.html('<h3 class="section">Price data</h3>')
    refreshed = pd.Timestamp(meta["refreshed_at"])
    st.html(f'<p class="lede tight">Downloaded {ui.short_day(refreshed.tz_convert(ui.LOCAL))} at {ui.clock(refreshed)}. '
            f"{meta['silver_rows']:,} daily prices passed every check.</p>")
    coverage = frame.groupby("symbol").open_time.agg(["min", "max", "count"])
    rows = [[ui.name(s), f"{c['min']:%d %b %Y}", f"{c['max']:%d %b %Y}", c["count"]]
            for s, c in coverage.iterrows()]
    st.html(ui.table(["Coin", "First day used", "Latest close", "Days"], rows))


def training_details(report, latest):
    with st.expander("How the model was trained and tested"):
        st.write(f"{latest.model} v{latest.version}, trained on {report['training_count']:,} rows from "
                 f"{report['training_start']} to {report['training_end']} with scikit-learn "
                 f"{report['sklearn_version']}. Snapshot {latest.snapshot_id}. Inputs {latest.features}")
        st.dataframe(report["folds"], hide_index=True)


def check_view(meta, frame, history):
    report = ledger.latest_report()
    if report:
        replay_section(report, history)
    else:
        heading("Nothing to check yet.", "Make a forecast and its test on past prices will show up here.")
    if not meta:
        return
    price_section(meta, frame)
    if report:
        training_details(report, history.iloc[0])
    if st.button("Get prices again"):
        run("refresh")


def main():
    st.set_page_config(page_title="Daily close", layout="wide")
    styles = Path(__file__).with_name("dashboard.css").read_text()
    st.html(f"<style>{ui.color_css()}\n{styles}</style>")
    st.html('<h1 class="brand">Daily close<span>Crypto Market Intelligence</span></h1>')
    meta = frame = None
    try:
        meta, frame = market.load_market()
    except FileNotFoundError:
        pass
    except (ValueError, OSError, KeyError) as exc:
        st.error(f"The saved prices can't be read. {exc}")
    history = ledger.history()
    forecast, record, check = st.tabs(["Forecast", "Track record", "Model check"])
    with forecast:
        forecast_view(meta, frame, history)
    with record:
        record_view(history)
    with check:
        check_view(meta, frame, history)


if __name__ == "__main__":
    main()

"""Local research dashboard. Reading a view never trains, issues or evaluates."""

import logging
from pathlib import Path

import pandas as pd
import streamlit as st

from src import dashboard as ui
from src import ledger, market

logger = logging.getLogger(__name__)
RECENT = 30  # Rows of history shown before the rest folds away.
ACTIONS = {
    "refresh": (market.refresh, "Checking closed days for all three coins…"),
    "issue": (ledger.issue, "Testing on past prices, then fitting the model…"),
    "evaluate": (ledger.evaluate, "Scoring…"),
}


def utc_now():
    return pd.Timestamp.now(tz="UTC")


def heading(title, lede=""):
    st.html(f'<h2 class="headline">{title}</h2>' + (f'<p class="lede">{lede}</p>' if lede else ""))


def run(action):
    work, message = ACTIONS[action]
    try:
        with st.spinner(message):
            result = work()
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
        ends = f"Closes in {ui.duration(left)}" if left > pd.Timedelta(0) else "This day is over"
        st.html(f'<p class="lede tight">{ui.day(cutoff)}. {ends}. {shown.why}</p>')
    else:
        st.html(f'<p class="lede tight">{shown.why}</p>')


def forecast_view(meta, frame, history):
    step = ui.next_step(meta, history, utc_now())
    if meta:
        cutoff = pd.Timestamp(meta["cutoff"])
        batch = history[history.cutoff == cutoff]
        heading(ui.headline(batch, cutoff))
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
    if batch.empty:
        return
    st.html(ui.forecast_table(batch))
    closes = frame[frame.open_time == cutoff - market.DAY].set_index("symbol").close
    if (batch.reference_close != batch.symbol.map(closes)).any():
        st.warning("Binance has since revised a closing price. Saved forecasts keep the original.")
    st.html('<p class="note">Closing prices from Binance, in USDT. “Give or take” is the model’s average miss '
            "when tested on 90 past days, so bigger misses are normal. A green line rose over the days shown and "
            "a red one fell. “Down” includes no change. A low, mid or high move is how far the price may go, "
            "up or down, compared with that coin’s own past year. High means more risk. "
            "This is research, not trading advice.</p>")


def record_view(history):
    if history.empty:
        heading("No forecasts yet.", "Each one you save will show up here, along with what really happened.")
        return
    title = st.empty()
    left, right = st.columns(2)
    symbol = left.segmented_control("Coin", ["All", *market.SYMBOLS], default="All", required=True,
                                    format_func=lambda s: "All coins" if s == "All" else ui.name(s),
                                    label_visibility="collapsed")
    span = right.segmented_control("Period", ["30 days", "90 days", "All time"], default="90 days",
                                   required=True, label_visibility="collapsed")
    shown = history if symbol == "All" else history[history.symbol == symbol]
    if span != "All time":
        shown = shown[shown.target_at > history.target_at.max() - pd.Timedelta(span)]
    scored = shown[shown.status == "Evaluated"]
    with title.container():
        if scored.empty:
            heading("Nothing scored yet.", "The first result arrives after the day closes.")
        else:
            s = ui.live_scores(scored)
            heading(f"{int(scored.correct.sum())} of {len(scored)} calls were right.",
                    f"That is {s['right']:.0%}. Making the same call every day would have got "
                    f"{s['guess_right']:.0%}. Price forecasts were off by {s['miss']:.1%} on average.")
    st.html(ui.track_record(shown))
    st.html(ui.history_table(shown.head(RECENT)))
    if len(shown) > RECENT:
        st.html(ui.history_table(shown.iloc[RECENT:], more=f"Show {len(shown) - RECENT} older"))
    st.download_button("Download as CSV", shown.to_csv(index=False), "forecast-history.csv", "text/csv")


def scores_table(scores):
    def cell(value, spec):
        return "" if value is None or pd.isna(value) else format(value, spec)

    st.html(ui.table(
        ["Method", "Forecasts", "Right", "Brier", "Log loss", "Average miss", "RMSE"],
        [("", [s["model"], s["n"], cell(s["accuracy"], ".1%"), cell(s["brier"], ".4f"),
               cell(s["log_loss"], ".4f"), cell(s["mae"], ".2%"), cell(s["rmse"], ".2%")]) for s in scores],
        more="All scores"))


def check_view(meta, frame, history):
    report = ledger.latest_report()
    if report:
        title = st.empty()
        symbol = st.segmented_control("Tested on", ["All", *market.SYMBOLS], default="All", required=True,
                                      format_func=lambda s: "All coins" if s == "All" else ui.name(s),
                                      label_visibility="collapsed")
        scores = report["metrics"] if symbol == "All" else report["by_symbol"][symbol]
        summary = ui.replay_scores(scores)
        with title.container():
            heading(ui.verdict(summary), "The model was tested on 90 past days it had not seen. "
                    "That is a short test, so a small gap can be luck.")
        st.html(ui.versus(summary))
        scores_table(scores)

        evaluated = history[history.status == "Evaluated"]
        if symbol != "All":
            evaluated = evaluated[evaluated.symbol == symbol]
        st.html('<h3 class="section">Forecasts saved before the close</h3>')
        if evaluated.empty:
            st.html('<p class="lede tight">None scored yet. This is the fairer test, because nobody knew the answer.</p>')
        else:
            live = ui.live_scores(evaluated)
            st.html(f'<p class="lede tight">{ui.verdict(live)} {len(evaluated)} scored so far.</p>' + ui.versus(live))
            scores_table(ledger.prospective_scores(evaluated))
    else:
        heading("Nothing to check yet.", "Make a forecast and its test on past prices will show up here.")
    if not meta:
        return

    st.html('<h3 class="section">Price data</h3>')
    refreshed = pd.Timestamp(meta["refreshed_at"])
    st.html(f'<p class="lede tight">Downloaded {ui.short_day(refreshed.tz_convert(ui.LOCAL))} at {ui.clock(refreshed)}. '
            f"{meta['silver_rows']:,} daily prices passed every check.</p>")
    coverage = frame.groupby("symbol").open_time.agg(["min", "max", "count"])
    rows = [("", [ui.name(s), f"{c['min']:%d %b %Y}", f"{c['max']:%d %b %Y}", c["count"]])
            for s, c in coverage.iterrows()]
    st.html(ui.table(["Coin", "First day used", "Latest close", "Days"], rows))
    if report:
        with st.expander("How the model was trained and tested"):
            latest = history.iloc[0]
            st.write(f"{latest.model} v{latest.version}, trained on {report['training_count']:,} rows from "
                     f"{report['training_start']} to {report['training_end']} with scikit-learn "
                     f"{report['sklearn_version']}. Snapshot {latest.snapshot_id}. Inputs {latest.features}")
            st.dataframe(report["folds"], hide_index=True)
    if st.button("Get prices again"):
        run("refresh")


def main():
    st.set_page_config(page_title="Daily close", layout="wide")
    st.html(Path(__file__).with_name("dashboard.css"))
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

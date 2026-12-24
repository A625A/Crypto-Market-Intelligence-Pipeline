"""Local research dashboard. Reading a view never trains, issues or evaluates."""

import logging
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

from src import charts, ledger, market
from src import dashboard as ui

logger = logging.getLogger(__name__)
ACTIONS = {
    "refresh": (market.refresh, "Checking closed days for all three coins…"),
    "issue": (ledger.issue, "Testing on past prices, then fitting the model…"),
    "evaluate": (ledger.evaluate, "Scoring…"),
}
FORECAST_NOTES = """<details><summary>Definitions</summary><dl class="terms">
<dt>Return</dt><dd>Forecast change from the last close to the next one.</dd>
<dt>Typical miss</dt><dd>The model's average error over 90 replayed days. Larger misses are normal.</dd>
<dt>P(up)</dt><dd>Chance of a higher close. The bar grows from 50%, which is a coin flip. Down includes no change.</dd>
<dt>Expected move</dt><dd>Average daily move over the last 7 days, up or down, ranked against the coin's own past year.
High means more risk, so bet less, on paper only.</dd>
<dt>Vol 30d, yr</dt><dd>Standard deviation of the last 30 daily returns, scaled to a year.</dd></dl></details>"""
CHART_KEY = """<p class="note"><i class="swatch open"></i>Forecast and typical miss
<i class="swatch right"></i>Right call <i class="swatch wrong"></i>Wrong call. Lower bars show the actual daily return.</p>"""
SCORE_NOTES = """<details><summary>Definitions</summary><dl class="terms">
<dt>95% range</dt><dd>Where the true hit rate could plausibly be. It treats calls as independent, but coins move
together, so the real range is wider.</dd>
<dt>Brier, log loss</dt><dd>How far the probabilities were from what happened. Lower is better.</dd>
<dt>MAE, RMSE</dt><dd>Size of the return errors. RMSE punishes big misses more. Lower is better.</dd>
<dt>Replay</dt><dd>The model was tested on 90 past days it had not seen. Useful, but we chose the model knowing
those days exist, so live scores count for more.</dd></dl></details>"""


def utc_now():
    return pd.Timestamp.now(tz="UTC")


def panel(title, detail=""):
    st.html(f'<h2 class="panel">{title}<span>{detail}</span></h2>')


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
        st.warning("Those forecasts can't be scored from this download. Try getting prices again from Data.")
        return
    st.rerun()


@st.fragment(run_every="60s")
def status_bar(meta, history, shown):
    """What the page is based on. Redraws the page when a new day makes another step due."""
    now = utc_now()
    if ui.next_step(meta, history, now) != shown:
        st.rerun()
    pairs = []
    if meta:
        cutoff = pd.Timestamp(meta["cutoff"])
        left = cutoff + market.DAY - now
        pairs = [("Prices to", f"{cutoff:%Y-%m-%d %H:%M} UTC"),
                 ("Next close", f"in {ui.duration(left)}, {ui.clock(cutoff)} Guatemala" if left > pd.Timedelta(0) else "passed"),
                 ("Snapshot", meta["snapshot_id"][:12]),
                 ("Scored", int((history.status == "Evaluated").sum()))]
    st.html(f'<div class="status"><h1>Daily close</h1>{ui.facts(pairs)}</div>')


def forecast_view(meta, frame, history, step):
    with st.container(horizontal=True, vertical_alignment="center", key="step"):
        st.html(f'<p class="step">{step.why}</p>', width="content")
        if step.action and st.button(step.label, type="primary"):
            run(step.action)
    if not meta:
        return
    cutoff = pd.Timestamp(meta["cutoff"])
    batch = history[history.cutoff == cutoff]
    report = ledger.latest_report() if not batch.empty else None
    miss = {s: scores[0]["mae"] for s, scores in report["by_symbol"].items()} if report else {}
    st.html(ui.forecast_table(frame, history, batch, miss))
    closes = frame[frame.open_time == cutoff - market.DAY].set_index("symbol").close
    if (batch.reference_close != batch.symbol.map(closes)).any():
        st.warning("Binance has since revised a closing price. Saved forecasts keep the original.")

    with st.container(horizontal=True, vertical_alignment="center", key="range"):
        st.html(CHART_KEY, width="stretch")
        days = st.segmented_control("History", [30, 90, 180], default=90, required=True,
                                    format_func=lambda n: f"{n}d", label_visibility="collapsed")
    candles = market.load_candles(meta)
    forecasts = {row.symbol: row for row in batch.itertuples()}
    for column, symbol in zip(st.columns(3, gap="medium"), market.SYMBOLS):
        coin = candles[candles.symbol == symbol].tail(days)
        change = coin.close.iloc[-1] / coin.close.iloc[0] - 1
        with column:
            panel(f"{ui.ticker(symbol)}/USDT", f"{days}d {ui.signed(change, 1)}")
            st.altair_chart(charts.price_chart(coin, forecasts.get(symbol), miss.get(symbol, 0)), theme=None)
            st.altair_chart(charts.call_chart(history[history.symbol == symbol], coin.open_time.iloc[0], cutoff), theme=None)
    st.html(f'<p class="note">{ui.disagreements(batch)}</p>{FORECAST_NOTES}')


def evaluation_view(history):
    report = ledger.latest_report()
    evaluated = history[history.status == "Evaluated"]
    if not report:
        st.html('<p class="step">Nothing to evaluate yet. Save a forecast, and its replay on past prices shows up here.</p>')
        return
    symbol = st.segmented_control("Coin", ["All", *market.SYMBOLS], default="All", required=True,
                                  format_func=lambda s: "All" if s == "All" else ui.ticker(s),
                                  label_visibility="collapsed")
    replay = report["metrics"] if symbol == "All" else report["by_symbol"][symbol]
    if symbol != "All":
        evaluated = evaluated[evaluated.symbol == symbol]
    sections = [("Replay on 90 past days", replay)]
    if not evaluated.empty:
        live = ledger.prospective_scores(evaluated) + ui.live_benchmarks(evaluated)
        sections.insert(0, ("Live, saved before the close", live))
    panel("Model against simple guesses")
    st.html(ui.score_table(sections))
    if evaluated.cutoff.nunique() < 10:
        st.html('<p class="note">Charts appear after 10 scored days.</p>' + SCORE_NOTES)
        return
    for column, (title, detail, draw) in zip(st.columns(3, gap="medium"), [
        ("Hit rate, last 30 days", "Grey is what chance alone gives", charts.rolling_hit_rate),
        ("Gain over a coin flip", "Running Brier total, rising is better", charts.skill_chart),
        ("Reliability", "Number of calls at each point", charts.reliability_chart),
    ]):
        with column:
            panel(title, detail)
            st.altair_chart(draw(evaluated), theme=None)
    st.html(SCORE_NOTES)


def data_view(meta, frame, history):
    if not history.empty:
        panel("Saved forecasts", f"{len(history)} rows")
        number = st.column_config.NumberColumn
        returns = {c: number(format="%+.2f%%") for c in ("Forecast return", "Actual return")}
        closes = {c: number(format="%,.2f") for c in ("Forecast close", "Actual close")}
        st.dataframe(ui.ledger_table(history), hide_index=True, height=420, row_height=28, placeholder="",
                     column_config={**returns, **closes, "P(up)": number(format="%.1f%%"), "Brier": number(format="%.3f")})
    if not meta:
        return
    panel("Price data")
    coverage = frame.groupby("symbol").open_time.agg(["min", "max", "count"])
    st.html(f'<p class="status">{ui.facts([
        ("Snapshot", meta["snapshot_id"]), ("Downloaded", f"{pd.Timestamp(meta['refreshed_at']):%Y-%m-%d %H:%M} UTC"),
        ("Candles checked", f"{meta['silver_rows']:,}"),
        ("Days used per coin", f"{coverage['count'].min():,}"), ("From", f"{coverage['min'].min():%Y-%m-%d}"),
    ])}</p>')
    report = ledger.latest_report()
    if report:
        panel("Model")
        latest = history.iloc[0]
        st.html(f'<p class="status">{ui.facts([
            ("Name", f"{latest.model} {latest.version}"), ("Trained on", f"{report['training_count']:,} rows"),
            ("From", report["training_start"]), ("To", report["training_end"]),
            ("scikit-learn", report["sklearn_version"]),
        ])}</p>')
        with st.expander("Replay folds"):
            st.dataframe(report["folds"], hide_index=True)
    if st.button("Get prices again"):
        run("refresh")


def main():
    st.set_page_config(page_title="Daily close", layout="wide")
    styles = Path(__file__).with_name("dashboard.css").read_text()
    st.html(f"<style>{ui.color_css()}\n{styles}</style>")
    meta = frame = None
    try:
        meta, frame = market.load_market()
    except FileNotFoundError:
        pass
    except (ValueError, OSError, KeyError) as exc:
        st.error(f"The saved prices can't be read. {exc}")
    history = ledger.history()
    step = ui.next_step(meta, history, utc_now())
    status_bar(meta, history, step)
    forecast, evaluation, data = st.tabs(["Forecast", "Evaluation", "Data"])
    with forecast:
        forecast_view(meta, frame, history, step)
    with evaluation:
        evaluation_view(history)
    with data:
        data_view(meta, frame, history)


if __name__ == "__main__":
    main()

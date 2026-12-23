"""Local research dashboard. Reading a view never trains, issues or evaluates."""

from html import escape
import logging
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import ledger, market

LOCAL = ZoneInfo("America/Guatemala")
logger = logging.getLogger(__name__)


def both_times(value):
    t = pd.Timestamp(value)
    return f"{t.tz_convert(LOCAL):%d %b %Y · %H:%M:%S} Guatemala  /  {t:%d %b %Y · %H:%M:%S} UTC"


def duration(seconds):
    minutes = int(seconds // 60)
    return f"{minutes // 60}h {minutes % 60:02d}m" if minutes else "under a minute"


@st.fragment(run_every="30s")
def deadline(cutoff, issued):
    now = pd.Timestamp.now(tz="UTC")
    target = cutoff + market.DAY
    if now >= target:
        st.warning(f"Target candle {cutoff:%d %b %Y} UTC closed at {both_times(target)}. "
                   "Refresh market data, then evaluate saved forecasts.")
        return
    if not issued:
        st.caption("Generate and save forecasts before the target closes.")
    remaining = duration((target - now).total_seconds())
    st.html(f"""<div class="deadline"><div><strong>Target candle · {cutoff:%d %b %Y} UTC</strong>
        <div class="quiet">Evaluate at {both_times(target)}</div></div>
        <div><strong>{remaining}</strong> remaining · Open</div></div>""")


def color(number):
    return "gain" if number > 0 else "loss" if number < 0 else ""


def quotes(frame, batch):
    forecasts = batch.set_index("symbol")
    rows = []
    for symbol in market.SYMBOLS:
        last = frame[frame.symbol == symbol].iloc[-1]
        values = "<td>—</td>" * 4 + "<td>Unissued</td>"
        if symbol in forecasts.index:
            f = forecasts.loc[symbol]
            values = f"""<td>{f.probability_up:.2%}</td><td>{escape(f.direction)}</td>
                <td class="{color(f.expected_return)}">{f.expected_return:+.3%}</td>
                <td class="estimate">{f.predicted_close:,.2f}</td><td>{escape(f.status)}</td>"""
        rows.append(f"""<tr><th scope="row">{symbol[:-4]}<span> / USDT</span></th>
            <td>{last.close:,.2f}</td><td class="{color(last.return_1d)}">{last.return_1d:+.2%}</td>
            {values}</tr>""")
    st.html(f"""<div class="quotes"><table aria-label="Daily closes and forecasts in USDT">
        <thead><tr><th>Spot pair</th><th>Last close</th><th>1d change</th><th>P(Up)</th>
        <th>Direction</th><th>Expected return</th><th>Forecast close</th><th>Status</th>
        </tr></thead><tbody>{''.join(rows)}</tbody></table></div>""")


def chart(frame, batch):
    pair, period = st.columns([2, 1])
    symbol = pair.segmented_control("Spot pair", market.SYMBOLS, default=market.SYMBOLS[0],
                                    format_func=lambda s: s[:-4], required=True,
                                    label_visibility="collapsed")
    days = period.segmented_control("History", [30, 90, 365], default=90, required=True,
                                    format_func=lambda n: f"{n}D", label_visibility="collapsed")
    series = frame.loc[frame.symbol == symbol].tail(days)
    forecast = batch.loc[batch.symbol == symbol]
    dates = series.open_time.dt.date
    fig = go.Figure()
    fig.add_scatter(x=dates, y=series.close, mode="lines", name=f"{symbol[:-4]} close",
                    line=dict(color="#77d9be", width=2),
                    hovertemplate="%{x|%d %b %Y} · %{y:,.2f} USDT<extra>Observed</extra>")
    if not forecast.empty:
        f = forecast.iloc[0]
        fig.add_scatter(x=[dates.iloc[-1], f.cutoff.date()], y=[f.reference_close, f.predicted_close],
                        mode="lines+markers", name="Forecast", line=dict(color="#ffca79", dash="dot"),
                        marker=dict(symbol="diamond", size=[0, 11]),
                        hovertemplate="%{x|%d %b %Y} · %{y:,.2f} USDT<extra>Forecast</extra>")
    fig.update_layout(
        height=276, margin=dict(t=30, l=12, b=28, r=84), showlegend=True,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#aebdc6", size=13), legend=dict(orientation="h", y=1.04, yanchor="bottom"),
        xaxis=dict(showgrid=False, nticks=7, tickformat="%d %b", fixedrange=True),
        yaxis=dict(automargin=True, gridcolor="#273137", tickformat=",.2f", side="right", fixedrange=True),
    )
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False},
                    alt=f"{symbol} daily closes in USDT by UTC candle date. Forecast in amber.")
    st.caption("Binance spot · Daily closes in USDT by UTC candle date."
               + (" The diamond marks the model estimate." if not forecast.empty else ""))


def market_view(meta, frame, history):
    cutoff = pd.Timestamp(meta["cutoff"])
    batch = history[history.cutoff == cutoff]
    deadline(cutoff, not batch.empty)
    quotes(frame, batch)
    if not batch.empty:
        run = batch.iloc[0]
        delay = duration((run.issued_at - cutoff).total_seconds())
        st.caption(f"Issued {both_times(run.issued_at)} · {delay} after cutoff · "
                   f"{duration(run.horizon_seconds)} to close at issue")
        if any(row.reference_close != frame.loc[frame.symbol == row.symbol, "close"].iloc[-1]
               for row in batch.itertuples()):
            st.warning("Binance revised a reference close. History preserves the original forecasts and prices.")
    chart(frame, batch)
    st.caption(f"Latest completed candle · {(cutoff - market.DAY):%d %b %Y} UTC   /   "
               f"Information cutoff · {both_times(cutoff)}")
    st.caption("Refresh after 18:00 Guatemala to issue the next daily forecast. "
               "Up requires P(Up) above 50%. Non-up includes a flat close. "
               "The separate return estimate can have a different sign.")


def history_view(history):
    if history.empty:
        st.info("No forecasts recorded. Generate the first batch in Market & forecast.")
        return
    left, right = st.columns(2)
    symbol = left.selectbox("Spot pair", ["All pairs", *market.SYMBOLS])
    dates = history.issued_at.dt.tz_convert(LOCAL).dt.date
    span = right.date_input("Issue dates in Guatemala", (dates.min(), dates.max()))
    selected = history.copy()
    if symbol != "All pairs":
        selected = selected[selected.symbol == symbol]
    if len(span) == 2:
        selected = selected.loc[dates.loc[selected.index].between(*span)]
    if selected.empty:
        st.info("No saved forecasts match these filters.")
        return
    selected["issued_at"] = selected.issued_at.dt.tz_convert(LOCAL).dt.strftime("%d %b %Y %H:%M:%S")
    selected["target_at"] = selected.target_at.map(both_times)
    selected["correct"] = selected.correct.map({1: "Correct", 0: "Miss"})
    st.caption("Issue times in Guatemala · Prices and absolute errors in USDT · Pending outcomes shown as —")
    columns = {"issued_at": "Issued", "symbol": "Asset", "status": "Status", "reference_close": "Reference",
               "predicted_close": "Forecast", "actual_close": "Actual", "direction": "Call",
               "actual_direction": "Outcome", "correct": "Direction", "price_error": "Abs. error"}
    for key in ["reference_close", "predicted_close", "actual_close", "price_error"]:
        selected[key] = selected[key].map(lambda v: f"{v:,.2f}" if pd.notna(v) else "—")
    st.table(selected[list(columns)].fillna("—").rename(columns=columns), hide_index=True)
    with st.expander("Returns, probability scores and evaluation times"):
        details = {"symbol": "Asset", "target_at": "Evaluate at", "probability_up": "P(Up)",
                   "expected_return": "Expected", "actual_return": "Realized",
                   "return_error": "Abs. return error", "brier": "Brier", "log_loss": "Log loss"}
        for key in ["probability_up", "expected_return", "actual_return", "return_error"]:
            selected[key] = selected[key].map(lambda v: f"{v:.3%}" if pd.notna(v) else "—")
        st.table(selected[list(details)].fillna("—").rename(columns=details), hide_index=True)
    st.download_button("Download filtered history", history.loc[selected.index].to_csv(index=False),
                       "forecast-history.csv", "text/csv")


def metrics_table(scores):
    table = pd.DataFrame(scores)
    for name in ["accuracy", "mae", "rmse"]:
        table[name] = table[name].map(lambda v: f"{v:.3%}" if pd.notna(v) else "—")
    for name in ["brier", "log_loss"]:
        table[name] = table[name].map(lambda v: f"{v:.5f}" if pd.notna(v) else "—")
    table.columns = ["Model", "Rows", "Accuracy", "Brier", "Log loss", "MAE", "RMSE"]
    st.table(table, hide_index=True)


def quality_view(meta, frame, history):
    st.subheader("Historical validation")
    report = ledger.latest_report()
    if report:
        run = history.iloc[0]
        st.caption(f"{run.model} v{run.version} · {report['training_count']:,} labeled rows · "
                   f"{report['training_start']} to {report['training_end']} UTC · 3 expanding folds")
        segment = st.selectbox("Validation sample", ["All pairs", *market.SYMBOLS])
        scores = report["metrics"] if segment == "All pairs" else report["by_symbol"][segment]
        metrics_table(scores)
        candidate, frequency, coin, zero = scores
        if candidate["accuracy"] < max(frequency["accuracy"], coin["accuracy"]):
            st.caption("Direction accuracy trails a naive benchmark on this sample.")
        if candidate["mae"] > zero["mae"]:
            st.caption("The zero-return benchmark has lower mean absolute error on this sample.")
        st.caption("Lower is better for all losses. MAE and RMSE measure return errors. "
                   "The historical sample can include exchange revisions and correlated assets.")
        with st.expander("Training and replay details"):
            st.write(f"Forecast snapshot {run.snapshot_id} · scikit-learn {report['sklearn_version']}")
            st.write(f"Inputs {run.features}")
            st.dataframe(report["folds"], hide_index=True)
    else:
        st.info("Generate forecasts to fit logistic and Ridge regression and save a validation report.")
    evaluated = history[history.status == "Evaluated"]
    st.subheader(f"Prospective performance · {len(evaluated)} evaluated")
    if evaluated.empty:
        st.caption("No scored live forecasts yet. Refresh and evaluate after the target close.")
    else:
        metrics_table(ledger.prospective_scores(evaluated))
    st.subheader("Market data")
    if meta:
        fresh = pd.Timestamp(meta["cutoff"]) == pd.Timestamp.now(tz="UTC").normalize()
        st.write(("Current" if fresh else "Stale") + " · Last successful refresh " + both_times(meta["refreshed_at"]))
        st.caption(f"Binance spot · {meta['silver_rows']:,} validated candles · "
                   f"{meta['gold_rows']:,} feature rows · {frame.isna().sum().sum()} missing values")
        coverage = frame.assign(date=frame.open_time.dt.date).groupby("symbol").date.agg(["min", "max", "count"])
        coverage.columns = ["First feature date", "Latest closed candle", "Complete days"]
        st.table(coverage)
    else:
        st.info("No verified market snapshot available.")
    st.caption("Market only. No news, macro, sentiment or CoinGecko inputs. "
               "Late issuance shortens the horizon. Research use only.")


def main():
    st.set_page_config(page_title="Daily close · Crypto Market Intelligence", layout="wide")
    st.html(Path(__file__).with_name("dashboard.css"))
    st.html('<div class="mast"><h1>Daily close</h1><span>Crypto Market Intelligence &nbsp; / &nbsp; Research v0.1</span></div>')
    overview, archive, quality = st.tabs(["Market & forecast", "Prediction history", "Model & data quality"])
    with overview:
        meta = frame = None
        try:
            meta, frame = market.load_market()
        except FileNotFoundError:
            pass
        except (ValueError, OSError, KeyError) as exc:
            st.error(f"Snapshot unavailable. {exc}")
        refresh, generate, evaluate = st.columns(3)
        reload_data = refresh.button("Refresh market data", width="stretch")
        save = generate.button("Generate and save forecasts", type="primary",
                               disabled=meta is None, width="stretch")
        score = evaluate.button("Evaluate completed forecasts", disabled=meta is None, width="stretch")
        if st.session_state.pop("refreshed", False):
            st.success("Verified all three pairs and saved a new snapshot.")
        try:
            if reload_data:
                with st.spinner("Checking closed candles for all three pairs…"):
                    market.refresh()
                st.session_state["refreshed"] = True
                st.rerun()
            elif save:
                with st.spinner("Running chronological validation and fitting models…"):
                    count = ledger.issue()
                st.success(f"Saved {count} forecasts." if count else "Already issued. Original forecasts preserved.")
            elif score:
                count = ledger.evaluate()
                st.info(f"Evaluated {count} forecasts." if count else
                        "No new closed targets in this snapshot. Refresh after the target closes.")
        except Exception as exc:
            logger.exception("event=action_failed")
            st.error(f"Action failed. Saved forecasts remain unchanged. {exc}")
        history = ledger.history()
        if meta:
            market_view(meta, frame, history)
        else:
            st.info("Refresh market data to load completed Binance candles. A connection is required for the first snapshot.")
    with archive:
        history_view(history)
    with quality:
        quality_view(meta, frame, history)


if __name__ == "__main__":
    main()

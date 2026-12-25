import tomllib
from pathlib import Path

import pandas as pd
import pytest
import requests
from streamlit.testing.v1 import AppTest

from src import charts, ledger, market
from src import dashboard as ui
from src.price_range import PriceRange

APP = str(Path(__file__).parents[1] / "app.py")
CUTOFF = pd.Timestamp("2026-01-02", tz="UTC")


def no_snapshot():
    raise FileNotFoundError


@pytest.fixture
def history():
    """Bitcoin scored for 1 January, Bitcoin and Solana open for 2 January."""
    return pd.DataFrame({
        "symbol": ["BTCUSDT", "SOLUSDT", "BTCUSDT"],
        "target_at": [CUTOFF + market.DAY, CUTOFF + market.DAY, CUTOFF],
        "cutoff": [CUTOFF, CUTOFF, CUTOFF - market.DAY],
        "reference_close": 100.0, "predicted_close": 102.0, "expected_return": .02,
        "probability_up": [.6, .4, .6], "direction": ["Up", "Non-up", "Up"],
        "actual_close": [None, None, 101.0], "actual_return": [None, None, .01],
        "actual_direction": [None, None, "Up"], "correct": [None, None, 1],
        "price_error": [None, None, 1.0], "return_error": [None, None, .01],
        "brier": [None, None, .16], "log_loss": [None, None, .51],
        "status": ["Pending", "Pending", "Evaluated"], "model": "test", "version": "test",
    }).astype({"actual_close": float, "actual_return": float, "correct": float,
               "price_error": float, "return_error": float})


@pytest.fixture
def frame():
    dates = pd.date_range(end=CUTOFF - market.DAY, periods=40)
    return pd.concat([pd.DataFrame({
        "symbol": symbol, "open_time": dates, "close": [100.0 + i for i in range(40)], "return_1d": .01,
    }) for symbol in market.SYMBOLS], ignore_index=True)


@pytest.fixture
def candles(frame):
    return frame.assign(open=frame.close - 1, high=frame.close + 2, low=frame.close - 2)


def page(app):
    return " ".join(block.proto.body for block in app.get("html"))


def test_dashboard_starts_without_network_or_training(tmp_path, monkeypatch):
    saved = ledger.history
    monkeypatch.setattr(ledger, "history", lambda: saved(tmp_path))
    monkeypatch.setattr(ledger, "latest_report", lambda: None)
    monkeypatch.setattr(market, "load_market", no_snapshot)
    app = AppTest.from_file(APP).run(timeout=15)
    assert not app.exception
    assert [tab.label for tab in app.tabs] == ["Forecast", "Evaluation", "Data"]
    assert [button.label for button in app.button] == ["Get prices"]
    assert "Nothing to evaluate yet." in page(app)


def test_next_step_walks_through_the_day(history):
    now = CUTOFF + pd.Timedelta(hours=2)
    meta = {"cutoff": CUTOFF.isoformat()}
    earlier = history[history.cutoff < CUTOFF].assign(status="Pending")

    assert ui.next_step(None, history, now).action == "refresh"
    assert ui.next_step(meta, history, now + market.DAY).action == "refresh"
    # Issuing first: yesterday can be scored any time, today's window closes.
    assert ui.next_step(meta, earlier, now).action == "issue"
    both = pd.concat([history[history.cutoff == CUTOFF], earlier])
    assert ui.next_step(meta, both, now).label == "Score 1 forecast"
    assert ui.next_step(meta, history, now).action is None


def test_failed_download_explains_itself(monkeypatch, history):
    def offline():
        raise requests.ConnectionError("Max retries exceeded")

    monkeypatch.setattr(ledger, "history", lambda: history)
    monkeypatch.setattr(ledger, "latest_report", lambda: None)
    monkeypatch.setattr(market, "load_market", no_snapshot)
    monkeypatch.setattr(market, "refresh", offline)
    app = AppTest.from_file(APP).run(timeout=15)
    app.button[0].click().run()
    assert "Check your connection" in app.error[0].value
    assert "Max retries" not in app.error[0].value


def test_streamlit_theme_matches_the_dashboard_colors():
    config = tomllib.loads((Path(APP).parent / ".streamlit" / "config.toml").read_text())
    assert config["theme"]["backgroundColor"] == ui.COLORS["page"]
    assert config["theme"]["textColor"] == ui.COLORS["ink"]


def test_whole_page_draws_once_today_is_saved(history, frame, candles, monkeypatch):
    shift = pd.Timestamp.now(tz="UTC").normalize() - CUTOFF
    today = CUTOFF + shift
    for column in ["cutoff", "target_at"]:
        history[column] += shift
    history["issued_at"] = history.cutoff
    frame["open_time"] += shift
    candles["open_time"] += shift
    model = dict(model="Logistic + Ridge", n=270, accuracy=.55, brier=.25, log_loss=.69, mae=.02, rmse=.03)
    report = dict(metrics=[model], by_symbol={s: [model] for s in market.SYMBOLS}, folds=[], sklearn_version="1",
                  training_count=100, training_start="2024-01-01", training_end="2026-01-01")
    meta = {"cutoff": today.isoformat(), "refreshed_at": today.isoformat(), "silver_rows": 120, "snapshot_id": "abc"}
    monkeypatch.setattr(ledger, "history", lambda: history)
    monkeypatch.setattr(ledger, "latest_report", lambda: report)
    monkeypatch.setattr(market, "load_market", lambda: (meta, frame))
    monkeypatch.setattr(market, "load_candles", lambda meta: candles)
    app = AppTest.from_file(APP).run(timeout=30)
    assert not app.exception
    assert [button.label for button in app.button] == ["Get prices again"]
    assert "Charts appear after 10 scored days." in page(app)


def test_forecast_table_shows_each_call_and_its_record(history, frame):
    html = ui.forecast_table(frame, history, history[history.cutoff == CUTOFF])
    assert "Forecast for the Fri 02 Jan close" in html
    assert html.count("▲ Up") == 1 and html.count("▼ Down") == 1 and html.count("None yet") == 1
    assert "60.0%" in html and "40.0%" in html
    assert "100% of 1" in html and '<span class="right">Right</span> +1.00%' in html


def test_models_that_disagree_are_named(history):
    batch = history[history.cutoff == CUTOFF]
    assert ui.disagreements(batch).startswith("SOL:")  # Leans down while its price estimate is up.
    assert ui.disagreements(batch[batch.symbol == "BTCUSDT"]) == ""


def test_expected_move_shows_before_a_forecast_and_warns_only_when_high(history, frame):
    last_week = frame.symbol.eq("BTCUSDT") & (frame.open_time >= CUTOFF - pd.Timedelta(days=7))
    frame.loc[last_week, "return_1d"] = .05
    html = ui.forecast_table(frame, history, history.iloc[:0])
    assert "±5.0% high, bet less" in html
    assert html.count("bet less") == 1 and html.count("±1.0% mid") == 2


def test_price_range_shows_before_a_forecast_and_stays_empty_without_enough_days(history, frame, monkeypatch):
    assert "80% range" in ui.forecast_table(frame, history, history.iloc[:0])
    assert " to " not in ui.forecast_table(frame, history, history.iloc[:0])
    monkeypatch.setattr(ui, "predict_price_range", lambda prices, symbol: PriceRange(95, 105, .8))
    assert ui.forecast_table(frame, history, history.iloc[:0]).count("95.00 to 105.00") == 3


def test_open_day_draws_the_range_with_or_without_a_forecast(history, candles):
    coin = candles[candles.symbol == "BTCUSDT"]
    forecast = next(history[history.cutoff == CUTOFF].itertuples())
    layers = [len(charts.price_chart(coin, f, r).to_dict()["layer"])
              for f, r in [(None, None), (None, PriceRange(95, 105, .8)), (forecast, PriceRange(95, 105, .8))]]
    assert layers == [3, 4, 5]


def test_hit_range_narrows_with_more_calls():
    assert ui.hit_range(.5, 10) == "24% to 76%"
    assert ui.hit_range(.5, 1000) == "47% to 53%"


def test_live_benchmarks_score_the_simple_guesses():
    days = pd.DataFrame({"actual_return": [.01, .02, .03, -.02]})
    same, coin_flip, zero = ui.live_benchmarks(days)
    assert same["accuracy"] == .75
    assert coin_flip["brier"] == .25
    assert zero["mae"] == pytest.approx(.02)


def test_ledger_table_names_each_result(history):
    table = ui.ledger_table(history.assign(issued_at=history.cutoff))
    assert table.Result.tolist() == ["Open", "Open", "Right"]
    assert table.Said.tolist() == ["Up", "Down", "Up"]


def test_candles_and_calls_share_the_same_days(history, candles):
    coin = candles[candles.symbol == "BTCUSDT"]
    forecast = next(history[history.cutoff == CUTOFF].itertuples())
    price = charts.price_chart(coin, forecast, PriceRange(95, 105, .8)).to_dict()
    calls = charts.call_chart(history[history.symbol == "BTCUSDT"], coin.open_time.iloc[0], CUTOFF).to_dict()
    assert price["layer"][0]["encoding"]["x"]["scale"] == calls["layer"][0]["encoding"]["x"]["scale"]


def test_skill_rises_when_the_probabilities_beat_a_coin_flip():
    days = pd.date_range("2026-01-01", periods=3, tz="UTC")
    chart = charts.skill_chart(pd.DataFrame({"cutoff": days, "brier": [.2, .2, .3]}))
    gains = [row["gain"] for rows in chart.to_dict()["datasets"].values() for row in rows if "gain" in row]
    assert gains == pytest.approx([.05, .10, .05])

import tomllib
from pathlib import Path

import pandas as pd
import pytest
import requests
from streamlit.testing.v1 import AppTest

from src import dashboard as ui
from src import ledger, market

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


def page(app):
    return " ".join(block.proto.body for block in app.get("html"))


def test_dashboard_starts_without_network_or_training(tmp_path, monkeypatch):
    saved = ledger.history
    monkeypatch.setattr(ledger, "history", lambda: saved(tmp_path))
    monkeypatch.setattr(ledger, "latest_report", lambda: None)
    monkeypatch.setattr(market, "load_market", no_snapshot)
    app = AppTest.from_file(APP).run(timeout=15)
    assert not app.exception
    assert [tab.label for tab in app.tabs] == ["Forecast", "Track record", "Model check"]
    assert [button.label for button in app.button] == ["Get prices"]
    assert "No forecasts yet." in page(app)


def test_track_record_filters_by_coin(history, monkeypatch):
    monkeypatch.setattr(ledger, "history", lambda: history)
    monkeypatch.setattr(ledger, "latest_report", lambda: None)
    monkeypatch.setattr(market, "load_market", no_snapshot)
    app = AppTest.from_file(APP).run(timeout=15)
    assert not app.exception
    assert "1 of 1 calls right." in page(app)
    app.segmented_control[0].set_value("SOLUSDT").run()
    assert not app.exception
    assert "Nothing scored yet." in page(app)
    assert "<b>Bitcoin</b>" not in page(app)


def test_forecast_page_offers_no_button_once_today_is_saved(history, frame, monkeypatch):
    today = pd.Timestamp.now(tz="UTC").normalize()
    shift = today - CUTOFF
    for column in ["cutoff", "target_at"]:
        history[column] += shift
    frame["open_time"] += shift
    meta = {"cutoff": today.isoformat(), "refreshed_at": today.isoformat(), "silver_rows": 120}
    monkeypatch.setattr(ledger, "history", lambda: history)
    monkeypatch.setattr(ledger, "latest_report", lambda: None)
    monkeypatch.setattr(market, "load_market", lambda: (meta, frame))
    app = AppTest.from_file(APP).run(timeout=15)
    assert not app.exception
    assert "Bitcoin leans up.\nSolana leans down." in page(app)
    assert [button.label for button in app.button] == ["Get prices again"]


def test_next_step_walks_through_the_day(history):
    now = CUTOFF + pd.Timedelta(hours=2)
    meta = {"cutoff": CUTOFF.isoformat()}
    earlier = history[history.cutoff < CUTOFF].assign(status="Pending")

    assert ui.next_step(None, history, now).action == "refresh"
    assert ui.next_step(meta, history, now + market.DAY).action == "refresh"
    # Issuing first: yesterday can be scored any time, today's window closes.
    assert ui.next_step(meta, earlier, now).action == "issue"
    both = pd.concat([history[history.cutoff == CUTOFF], earlier])
    assert ui.next_step(meta, both, now).label == "Score 1 finished forecast"
    assert ui.next_step(meta, history, now).action is None


def test_headline_names_each_lean(history):
    batch = history[history.cutoff == CUTOFF]
    assert ui.headline(batch, CUTOFF, CUTOFF) == "Bitcoin leans up.\nSolana leans down."
    assert ui.headline(batch.iloc[:0], CUTOFF, CUTOFF) == "No forecast yet for Friday’s close."


def test_headline_stops_forecasting_a_day_that_has_closed(history):
    assert ui.headline(history, CUTOFF, CUTOFF + market.DAY) == "Friday has closed."


def test_last_result_sums_up_the_newest_scored_day(history):
    assert ui.last_result(history) == "Last result, Thursday 1 January: right on Bitcoin."
    missed = history[history.status == "Evaluated"].assign(symbol="ETHUSDT", correct=0)
    both = pd.concat([history, missed])
    assert ui.last_result(both).endswith("right on Bitcoin and wrong on Ethereum.")
    assert ui.last_result(history[history.status == "Pending"]) == ""


def test_day_table_has_one_row_per_day_newest_first(history):
    html = ui.day_table(history, days=14)
    assert html.count("<tr>") == 3  # Header, 2 January, 1 January.
    assert html.index("Fri 2 Jan") < html.index("Thu 1 Jan")
    assert html.count('class="open"') == 2 and html.count('class="right"') == 1
    assert "Thu 1 Jan" not in ui.day_table(history, days=1)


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


def test_board_shows_each_forecast_and_flags_disagreement(history, frame):
    html = ui.forecast_board(frame, history[history.cutoff == CUTOFF], {"BTCUSDT": .02, "SOLUSDT": .02}, 30)
    assert "Friday 2 January" in html and "6:00 PM close" in html
    assert "▲ 60% chance up" in html and "▼ 60% chance down" in html
    assert html.count("Its price model disagrees") == 1  # Solana: leans down, price estimate up.
    assert html.count("Not forecast yet") == 1           # Ethereum
    assert html.count("data-tip") == 30 * len(market.SYMBOLS)


def test_track_record_handles_open_and_missing_days(history):
    html = ui.track_record(history)
    assert "1 of 1 right" in html and "0 of 0 right" in html
    assert "said up, moved +1.0%" in html and "no forecast" in html
    assert "said down, waiting" in ui.track_record(history[history.status == "Pending"])


def test_verdict_does_not_call_a_hair_a_win():
    level = dict(right=.556, guess_right=.537, miss=.02084, guess_miss=.02096)
    assert ui.verdict(level) == "Against a simple guess, level on direction and price."
    assert "ahead on direction and behind on price" in ui.verdict(
        dict(right=.6, guess_right=.5, miss=.03, guess_miss=.02))


def test_tables_escape_text():
    assert "<script>" not in ui.table(["A"], [["<script>"]])


def test_board_shows_each_coins_move_size_even_before_a_forecast(history, frame):
    frame.loc[frame.symbol == "SOLUSDT", "return_1d"] = -.034
    for batch in [history.iloc[:0], history[history.status == "Pending"]]:
        html = ui.forecast_board(frame, batch, {}, 30)
        assert html.count("Mid move, ±1.0%") == 2
        assert html.count("Mid move, ±3.4%") == 1


def test_board_says_bet_less_only_on_a_high_move(history, frame):
    last_week = frame.symbol.eq("BTCUSDT") & (frame.open_time >= CUTOFF - pd.Timedelta(days=7))
    frame.loc[last_week, "return_1d"] = .05
    html = ui.forecast_board(frame, history.iloc[:0], {}, 30)
    assert "High move, ±5.0%, bet&nbsp;less" in html
    assert html.count("bet&nbsp;less") == 1


def test_streamlit_theme_matches_the_dashboard_colors():
    config = tomllib.loads((Path(APP).parent / ".streamlit" / "config.toml").read_text())
    assert config["theme"]["backgroundColor"] == ui.COLORS["page"]
    assert config["theme"]["textColor"] == ui.COLORS["ink"]

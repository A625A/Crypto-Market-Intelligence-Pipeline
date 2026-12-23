from pathlib import Path

from streamlit.testing.v1 import AppTest

from src import ledger, market


def test_dashboard_starts_without_network_or_training(tmp_path, monkeypatch):
    history = ledger.history
    monkeypatch.setattr(ledger, "history", lambda: history(tmp_path))
    monkeypatch.setattr(ledger, "latest_report", lambda: None)
    monkeypatch.setattr(market, "load_market", lambda: (_ for _ in ()).throw(FileNotFoundError()))
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py")).run(timeout=15)
    assert not app.exception
    assert [tab.label for tab in app.tabs] == [
        "Market & forecast", "Prediction history", "Model & data quality",
    ]
    assert app.button[1].disabled
    assert app.info


def test_scored_history_filters_and_live_metrics(monkeypatch):
    import pandas as pd

    history = pd.DataFrame({
        "symbol": ["BTCUSDT", "SOLUSDT"], "issued_at": pd.to_datetime(
            ["2026-01-01T01:00Z", "2026-01-02T03:00Z"]),
        "target_at": pd.to_datetime(["2026-01-02T00:00Z", "2026-01-03T00:00Z"]),
        "reference_close": 100, "actual_close": [101, None], "predicted_close": 102,
        "direction": "Up", "actual_direction": ["Up", None], "correct": [1, None],
        "status": ["Evaluated", "Pending"], "price_error": [1, None],
        "expected_return": .02, "actual_return": [.01, None], "return_error": [.01, None],
        "probability_up": .6, "brier": [.16, None], "log_loss": [.51, None],
        "model": "test", "version": "test",
    })
    monkeypatch.setattr(ledger, "history", lambda: history)
    monkeypatch.setattr(ledger, "latest_report", lambda: None)
    monkeypatch.setattr(market, "load_market", lambda: (_ for _ in ()).throw(FileNotFoundError()))
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py")).run(timeout=15)
    assert not app.exception
    assert "1 evaluated" in app.subheader[1].value
    app.selectbox[0].select("BTCUSDT").run()
    assert app.table[0].value["Direction"].tolist() == ["Correct"]
    assert app.table[0].value["Issued"].tolist() == ["31 Dec 2025 19:00:00"]
    date = pd.Timestamp("2026-01-01").date()
    app.date_input[0].set_value((date, date)).run()
    assert not app.exception
    assert any("match these filters" in message.value for message in app.info)

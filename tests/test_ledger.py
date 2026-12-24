"""Exercise the issue/evaluate boundary without a network or a real clock."""
import math

import pandas as pd
import pytest

from src import ledger

DAY = pd.Timedelta(days=1)
START = pd.Timestamp("2026-03-05T00:00:00Z")


@pytest.fixture
def market_day(monkeypatch):
    def set_day(day, hours=3):
        cutoff = START + day * DAY
        frame = pd.DataFrame([
            (symbol, START + (i - 1) * DAY, [100., 98., 106.][i])
            for symbol in ledger.SYMBOLS for i in range(day + 1)
        ], columns=["symbol", "open_time", "close"])
        meta = dict(snapshot_id=f"day{day}", cutoff=cutoff.isoformat(),
                    refreshed_at=cutoff.isoformat())
        monkeypatch.setattr(ledger, "load_market", lambda root: (meta, frame))
        monkeypatch.setattr(ledger, "_now", lambda: cutoff + pd.Timedelta(hours=hours))

    set_day(0)
    predictions = [dict(symbol=s, probability_up=.4, expected_return=-.01)
                   for s in ledger.SYMBOLS]
    monkeypatch.setattr(ledger, "run_experiment", lambda frame: (
        predictions, {"training_end": "2026-03-03", "metrics": []}
    ))
    return set_day


def test_only_first_issue_survives_reopening_and_refresh(tmp_path, market_day):
    assert ledger.issue(tmp_path) == 3
    first = ledger.history(tmp_path)
    assert first.prediction_id.nunique() == 3
    assert first.status.eq("Pending").all()
    assert first.horizon_seconds.eq(21 * 3600).all()
    assert first.predicted_close.eq(99).all()
    assert first.target_at.eq(START + DAY).all()
    market_day(0, hours=19)
    assert ledger.issue(tmp_path) == 0
    pd.testing.assert_frame_equal(first, ledger.history(tmp_path))


def test_evaluation_uses_exact_close_once_even_after_missed_day(tmp_path, market_day):
    ledger.issue(tmp_path)
    assert ledger.evaluate(tmp_path) == 0
    market_day(0, hours=24)  # target closed, but no new snapshot
    assert ledger.evaluate(tmp_path) == 0
    with pytest.raises(ValueError, match="Refresh"):
        ledger.issue(tmp_path)
    market_day(2)
    assert ledger.evaluate(tmp_path) == 3
    result = ledger.history(tmp_path)
    assert result.actual_close.eq(98).all()
    assert result.actual_return.eq(-.02).all()
    assert result.correct.eq(1).all()
    assert result.price_error.eq(1).all()
    assert result.return_error.eq(.01).all()
    assert result.brier.iloc[0] == pytest.approx(.16)
    assert result.log_loss.iloc[0] == pytest.approx(-math.log(.6))
    assert result.status.eq("Evaluated").all()
    assert ledger.evaluate(tmp_path) == 0
    pd.testing.assert_frame_equal(result, ledger.history(tmp_path))


def test_failed_training_and_day_rollover_cannot_save(tmp_path, market_day, monkeypatch):
    ledger.issue(tmp_path)
    before = ledger.history(tmp_path)
    market_day(1)

    def fail(frame):
        raise ValueError("training failed")

    with monkeypatch.context() as patch:
        patch.setattr(ledger, "run_experiment", fail)
        with pytest.raises(ValueError, match="training failed"):
            ledger.issue(tmp_path)
    times = iter([START + DAY, START + 2 * DAY])
    monkeypatch.setattr(ledger, "_now", lambda: next(times))
    with pytest.raises(ValueError, match="window"):
        ledger.issue(tmp_path)
    pd.testing.assert_frame_equal(before, ledger.history(tmp_path))


def test_history_preserves_whole_and_fractional_seconds(tmp_path, market_day):
    ledger.issue(tmp_path)
    market_day(1, hours=3.0001)
    ledger.issue(tmp_path)
    saved = ledger.history(tmp_path)
    assert len(saved) == 6
    assert saved.issued_at.notna().all()
    assert ledger.evaluate(tmp_path) == 3
    scored = ledger.history(tmp_path).query("status == 'Evaluated'")
    summary, = ledger.prospective_scores(scored)
    assert summary["n"] == 3
    assert summary["accuracy"] == 1
    assert summary["rmse"] == pytest.approx(.01)

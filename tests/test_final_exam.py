import numpy as np
import pandas as pd
import pytest

from src.direction_signal import HOLDOUT_START
from src.final_exam import EXAM_END, run_exam


def prices(exam_move):
    """A quiet stretch, then the same move on every exam day, then wild days after the end."""
    days = pd.date_range(pd.Timestamp("2025-08-01", tz="UTC"), EXAM_END + pd.Timedelta(days=5))
    moves = np.where(np.arange(len(days)) % 2, 0.01, -0.01)
    moves[(days >= HOLDOUT_START) & (days <= EXAM_END)] = exam_move
    moves[days > EXAM_END] = 0.9
    return pd.DataFrame({"symbol": "BTCUSDT", "open_time": days, "return_1d": moves})


def test_exam_scores_only_the_held_out_days():
    exam = run_exam(prices(-0.02))
    assert exam.days == 96
    assert exam.bets.loc["Same bet", "total"] == pytest.approx(-2 * 96)


def test_size_guess_is_scored_against_same_as_today():
    # Only the first day surprises "same as today". The 7-day average needs a week to catch up.
    exam = run_exam(prices(-0.02))
    assert exam.miss_same_as_today == pytest.approx(0.01 / 96)
    assert exam.miss_7_days == pytest.approx(sum(range(1, 8)) / 7 * 0.01 / 96)
    assert not exam.size_passes


def test_bet_passes_only_with_a_smaller_swing_than_the_smaller_bet():
    # A coin that moves the same every day has no swing, so changing the bet only adds some.
    assert not run_exam(prices(-0.02)).bet_passes
    # 48 quiet days, then 48 wild ones that the labels can see coming.
    wild = [0.01, -0.01] * 24 + [0.1, -0.1] * 24
    assert run_exam(prices(wild)).bet_passes

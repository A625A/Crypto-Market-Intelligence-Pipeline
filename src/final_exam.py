"""Score the move size guess and "bet less" on days kept aside until now.

What matters most: the rules were saved before the scores were seen. An exam
you can retake with new rules proves nothing, so nothing here can be tuned.
The rules and the result are in docs/evaluation/final-exam.md.
"""

import logging
from typing import NamedTuple

import pandas as pd

from src.direction_signal import HOLDOUT_START
from src.market import load_market
from src.paper_bets import daily_guesses, score_bets

logger = logging.getLogger(__name__)
SNAPSHOT = "0a4aaaf9540a47d59c4f5d4928d078b9"
EXAM_END = pd.Timestamp("2026-12-22", tz="UTC")  # The last day in that snapshot.


class Exam(NamedTuple):
    days: int
    miss_7_days: float  # Average miss of our size guess, as a fraction.
    miss_same_as_today: float
    size_passes: bool
    bets: pd.DataFrame
    bet_passes: bool


def run_exam(prices: pd.DataFrame) -> Exam:
    """Apply both rules to the held-out days. Earlier days only serve as history."""
    guesses = daily_guesses(prices[prices["open_time"] <= EXAM_END])
    held_out = guesses[guesses["day"] >= HOLDOUT_START]
    actual = held_out["move"].abs()
    ours = (held_out["size"] - actual).abs().mean()
    simple = (held_out["size_before"] - actual).abs().mean()
    bets = score_bets(held_out)
    swing = bets["daily_swing"]
    return Exam(
        days=held_out["day"].nunique(),
        miss_7_days=float(ours),
        miss_same_as_today=float(simple),
        size_passes=bool(ours < simple),
        bets=bets,
        bet_passes=bool(swing["Half on high days"] < swing["Smaller bet"]),
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    _, market = load_market(snapshot_id=SNAPSHOT)
    for name, value in run_exam(market)._asdict().items():
        logger.info("%s: %s", name, value)

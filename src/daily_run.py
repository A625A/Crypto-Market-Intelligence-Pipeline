"""
Keep the live record going with one command: python -m src.daily_run

What matters most: running it twice, late, or after a missed day must never
change a saved forecast. ledger.py already promises that, so this file only
puts the dashboard's three buttons in order and stops at the first failure.
"""

import logging

from src import ledger, market

logger = logging.getLogger(__name__)


def run(root=market.ROOT) -> None:
    """Get new prices, score the forecasts that have closed, save the next one."""
    market.refresh(root)
    scored = ledger.evaluate(root)
    saved = ledger.issue(root)
    logger.info("Daily run finished: %d forecasts scored, %d saved.", scored, saved)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    run()

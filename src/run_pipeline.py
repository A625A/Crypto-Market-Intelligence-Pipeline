"""
Run the whole daily pipeline with one command: python -m src.run_pipeline

Each step is an existing module, run in its own process exactly as it would be
by hand. The first failure stops the run, so later steps never use stale input.
"""

import logging
import subprocess
import sys
from pathlib import Path

from src.extractors import coingecko, fred_macro


logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[1]

STEPS = [
    "src.extractors.binance",
    "src.extractors.coingecko",
    "src.extractors.fred_macro",
    "src.extractors.fear_greed",
    "src.transformers.clean_binance_ohlcv",
    "src.transformers.clean_coingecko_market_chart",
    "src.transformers.clean_fred_macro",
    "src.transformers.clean_greed_fear",
    "src.features.candle_features",
    "src.features.market_features",
    "src.features.macro_features",
    "src.features.sentiment_features",
    "src.features.modeling_dataset",
    "src.models.baseline",
]


def check_api_keys() -> None:
    """Report every missing key at once, before spending time on downloads."""
    problems = []
    for check in (fred_macro.get_fred_api_key, coingecko.get_coingecko_api_config):
        try:
            check()
        except (RuntimeError, ValueError) as error:
            problems.append(str(error))
    if problems:
        raise RuntimeError("Cannot start the pipeline. " + " ".join(problems))


def run_steps(steps: list[str]) -> None:
    for number, module in enumerate(steps, start=1):
        logger.info("Step %s/%s: %s", number, len(steps), module)
        result = subprocess.run([sys.executable, "-m", module], cwd=PROJECT_ROOT)
        if result.returncode != 0:
            raise RuntimeError(f"Pipeline stopped: {module} failed. See its log above.")


def main() -> None:
    check_api_keys()
    run_steps(STEPS)
    logger.info("Pipeline finished.")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        raise SystemExit(str(error)) from None

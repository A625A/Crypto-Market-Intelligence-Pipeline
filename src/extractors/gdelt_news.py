"""Count crypto news per past day, using the GDELT Project's public archive.

What matters most: a day's row holds only articles GDELT saw by the end of that
UTC day. GDELT writes one file per day of what it saw, so the file's date is
the proof, and publishers' own dates are never used.

Each daily file is about 35 MB and shrinks to one row here. Rows already saved
are kept, so a stopped run continues where it left off.

Data: The GDELT Project, https://www.gdeltproject.org/
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import io
import logging
from pathlib import Path
import zipfile

import pandas as pd
import requests

from src.storage import save


logger = logging.getLogger(__name__)
# GDELT's own storage bucket, over HTTPS.
URL = "https://storage.googleapis.com/data.gdeltproject.org/gkg/{:%Y%m%d}.gkg.csv.zip"
# Kept in the repo: tiny, free to share, and slow to download again.
NEWS_PATH = Path(__file__).resolve().parents[2] / "docs/evaluation/gdelt_crypto_news.csv"
CRYPTO_THEME = b"ECON_BITCOIN"
THEMES, TONE = 3, 7  # Column positions in GDELT's file.
SAVE_EVERY = 40


def summarize(file, date) -> dict:
    """Shrink one day's file to a row: all articles, crypto articles, their tone."""
    next(file)  # Column names.
    articles, tones = 0, []
    for line in file:
        articles += 1
        if CRYPTO_THEME not in line:  # Skips 99% of the lines quickly.
            continue
        fields = line.split(b"\t")
        if CRYPTO_THEME in fields[THEMES].split(b";"):
            # GDELT's first tone number: positive words minus negative words, in %.
            tones.append(float(fields[TONE].split(b",")[0]))
    return {
        "date": date.date().isoformat(),
        "articles": articles,
        "crypto_articles": len(tones),
        "crypto_tone": sum(tones) / len(tones) if tones else None,
    }


def fetch_day(date) -> dict | None:
    """One day's row, or None when GDELT has no file for that day."""
    response = requests.get(URL.format(date), timeout=120)
    if response.status_code == 404:
        logger.warning("GDELT has no file for %s", date.date())
        return None
    response.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        with archive.open(archive.namelist()[0]) as file:
            return summarize(file, date)


def collect(start, end, path=NEWS_PATH) -> pd.DataFrame:
    """Add every missing day from start to end to the file at path."""
    path = Path(path)
    saved = pd.read_csv(path) if path.exists() else pd.DataFrame(columns=["date"])
    wanted = [day for day in pd.date_range(start, end)
              if day.date().isoformat() not in set(saved["date"])]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for first in range(0, len(wanted), SAVE_EVERY):
            rows = [row for row in pool.map(fetch_day, wanted[first:first + SAVE_EVERY]) if row]
            if rows:
                new = pd.DataFrame(rows)
                saved = new if saved.empty else pd.concat([saved, new])
                saved = saved.sort_values("date", ignore_index=True)
                save(saved, path)
            logger.info("Checked %s of %s days", min(first + SAVE_EVERY, len(wanted)), len(wanted))
    return saved


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", required=True, help="First day, like 2025-01-01")
    parser.add_argument("--end", required=True, help="Last day, already over in UTC")
    arguments = parser.parse_args()
    collect(arguments.start, arguments.end)

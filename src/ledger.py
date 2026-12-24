"""Append a whole forecast batch or nothing. Outcomes never modify predictions."""

from contextlib import closing, contextmanager
import json
import logging
import math
import sqlite3
from uuid import uuid4

import pandas as pd

from src.forecasting import MODEL_VERSION, run_experiment
from src.market import DAY, FEATURES, ROOT, SYMBOLS, load_market

logger = logging.getLogger(__name__)
MODEL = "Logistic + Ridge"


def _now():
    return pd.Timestamp.now(tz="UTC")


@contextmanager
def _database(root):
    root.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(root / "forecasts.sqlite3")) as db, db:
        db.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE IF NOT EXISTS runs (
                target_at TEXT PRIMARY KEY, issued_at TEXT NOT NULL, cutoff TEXT NOT NULL,
                horizon_seconds REAL NOT NULL CHECK(horizon_seconds > 0),
                snapshot_id TEXT NOT NULL, model TEXT NOT NULL, version TEXT NOT NULL,
                training_cutoff TEXT NOT NULL, features TEXT NOT NULL, report TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS predictions (
                prediction_id TEXT PRIMARY KEY, target_at TEXT NOT NULL REFERENCES runs,
                symbol TEXT NOT NULL, reference_close REAL NOT NULL,
                direction TEXT NOT NULL, probability_up REAL NOT NULL,
                expected_return REAL NOT NULL, predicted_close REAL NOT NULL,
                UNIQUE(symbol, target_at)
            );
            CREATE TABLE IF NOT EXISTS outcomes (
                prediction_id TEXT PRIMARY KEY REFERENCES predictions,
                evaluated_at TEXT NOT NULL, outcome_snapshot TEXT NOT NULL,
                actual_close REAL NOT NULL, actual_return REAL NOT NULL,
                actual_direction TEXT NOT NULL, correct INTEGER NOT NULL,
                price_error REAL NOT NULL, return_error REAL NOT NULL,
                brier REAL NOT NULL, log_loss REAL NOT NULL
            );
        """)
        yield db


def history(root=ROOT):
    """One row per issued forecast, including pending ones."""
    with _database(root) as db:
        return pd.read_sql_query("""
            SELECT p.*, issued_at, cutoff, horizon_seconds, snapshot_id, model, version,
                   training_cutoff, features, evaluated_at, outcome_snapshot, actual_close,
                   actual_return, actual_direction, correct, price_error, return_error,
                   brier, log_loss,
                   CASE WHEN evaluated_at IS NULL THEN 'Pending' ELSE 'Evaluated' END AS status
            FROM predictions p JOIN runs USING (target_at)
            LEFT JOIN outcomes USING (prediction_id)
            ORDER BY target_at DESC, symbol
        """, db, parse_dates={
            field: {"format": "ISO8601", "utc": True}
            for field in ("target_at", "issued_at", "cutoff", "evaluated_at")
        })


def latest_report(root=ROOT):
    with _database(root) as db:
        row = db.execute("SELECT report FROM runs ORDER BY target_at DESC LIMIT 1").fetchone()
    return json.loads(row[0]) if row else None


def issue(root=ROOT):
    """Fit only on explicit request. The first committed run owns this target."""
    meta, frame = load_market(root)
    cutoff = pd.Timestamp(meta["cutoff"])
    target = cutoff + DAY
    if cutoff != _now().normalize() or frame.open_time.max() != cutoff - DAY:
        raise ValueError("Refresh market data first. Only the latest closed day can be used.")
    with _database(root) as db:
        if db.execute("SELECT 1 FROM runs WHERE target_at=?", (target.isoformat(),)).fetchone():
            return 0

    forecasts, report = run_experiment(frame)
    if sorted(f["symbol"] for f in forecasts) != sorted(SYMBOLS):
        raise ValueError("Expected one prediction for each asset.")
    closes = frame.loc[frame.open_time == cutoff - DAY].set_index("symbol").close
    rows = []
    for forecast in forecasts:
        symbol = forecast["symbol"]
        p, r = float(forecast["probability_up"]), float(forecast["expected_return"])
        close = float(closes[symbol])
        price = close * (1 + r)
        if not (0 <= p <= 1 and math.isfinite(price) and price > 0):
            raise ValueError("Invalid model output. No forecasts saved.")
        rows.append((uuid4().hex, target.isoformat(), symbol, close,
                     "Up" if p > .5 else "Non-up", p, r, price))

    with _database(root) as db:
        db.execute("BEGIN IMMEDIATE")
        issued = _now()
        if not cutoff <= pd.Timestamp(meta["refreshed_at"]) <= issued < target:
            raise ValueError("The issue window changed. Refresh and try again.")
        run = db.execute("""
            INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(target_at) DO NOTHING
        """, (target.isoformat(), issued.isoformat(), cutoff.isoformat(),
              (target - issued).total_seconds(), meta["snapshot_id"], MODEL, MODEL_VERSION,
              cutoff.isoformat(), json.dumps(FEATURES), json.dumps(report, allow_nan=False)))
        if not run.rowcount:
            return 0
        db.executemany("INSERT INTO predictions VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
    logger.info("event=issued target=%s snapshot=%s count=%d", target, meta["snapshot_id"], len(rows))
    return len(rows)


def evaluate(root=ROOT):
    """Append only exact, closed outcomes from the latest verified snapshot."""
    meta, frame = load_market(root)
    now = _now()
    available = min(now, pd.Timestamp(meta["cutoff"]))
    prices = frame.set_index(["symbol", "open_time"]).close
    pending = history(root).query("status == 'Pending'")
    outcomes = []
    for row in pending.itertuples():
        key = (row.symbol, row.target_at - DAY)
        if row.target_at > available or key not in prices:
            continue
        price = float(prices[key])
        actual = (price - row.reference_close) / row.reference_close
        up = actual > 0
        direction = "Up" if up else "Non-up"
        prob = row.probability_up if up else 1 - row.probability_up
        outcomes.append((
            row.prediction_id, now.isoformat(), meta["snapshot_id"], price, actual,
            direction, int(direction == row.direction), abs(price - row.predicted_close),
            abs(actual - row.expected_return), (row.probability_up - up) ** 2,
            -math.log(min(1 - 1e-15, max(1e-15, prob))),
        ))
    with _database(root) as db:
        count = db.executemany("""
            INSERT INTO outcomes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(prediction_id) DO NOTHING
        """, outcomes).rowcount
    logger.info("event=evaluated snapshot=%s count=%d", meta["snapshot_id"], count)
    return count


def prospective_scores(evaluated):
    """Keep versions separate as future models accumulate live results."""
    scores = []
    for (model, version), rows in evaluated.groupby(["model", "version"]):
        scores.append(dict(model=f"{model} v{version}", n=len(rows), accuracy=rows.correct.mean(),
                           brier=rows.brier.mean(), log_loss=rows.log_loss.mean(),
                           mae=rows.return_error.mean(), rmse=(rows.return_error ** 2).mean() ** .5))
    return scores

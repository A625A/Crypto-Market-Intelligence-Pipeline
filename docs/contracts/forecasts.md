# Gold forecast contracts · 0.1

The producer is src.ledger. Storage is data/prototype/forecasts.sqlite3.
ISO timestamps are UTC, IDs and version fields are text, prices are USDT and
returns are fractions. Required values are non-null. No API credentials.

| ID and key | Fields and behavior |
|---|---|
| F1 runs · target_at | One batch per exclusive target close. issued_at is actual UTC after fitting, cutoff and training_cutoff are the preceding midnight, horizon_seconds is positive. snapshot_id points to M3. model, version, JSON features and report preserve inputs, fit dates, integer counts, folds and validation metrics. Inapplicable metrics are null. |
| F2 predictions · prediction_id | Exactly one per (symbol, target_at), referencing F1. Positive reference_close, probability_up in [0,1], direction Up above 0.5 else Non-up, finite expected_return and positive predicted_close. All three or none in one transaction. Stale inputs and midnight rollover abort. First saved run wins even after refresh or version change. |
| F3 outcomes · prediction_id | Zero or one per F2. Match the same symbol at open_time = target_at minus one day, only when the snapshot cutoff and current time reach target_at. Store evaluated_at, outcome_snapshot, actual_close, actual_return, actual_direction, correct (0/1), absolute price_error and return_error, Brier and natural log loss. |

History left-joins F3. Missing outcomes stay pending with null outcome fields.
Re-evaluation leaves completed records unchanged even if an exchange revises a
price. No nearby substitution for a missing date. The latest Gold covers 706 days,
so evaluate regularly. Older missing targets require separately verified recovery.
The [protocol](../evaluation/protocol.md) defines scores and exclusions.
Run tests/test_ledger.py and tests/test_forecasting.py for these invariants.

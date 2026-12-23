# 0002 · Local market snapshots and an append-only forecast ledger

Implemented for the delegated V0.1 prototype on 2026-12-23 UTC. Revisit before
wider deployment. Covers REQ-001 through REQ-004 and preserves ADR 0001.

A mutable CSV plus a script would have fewer files but would lose the original
input on refresh and require manual locking across forecasts and outcomes.
A warehouse or service adds setup with no second consumer today.

Use local, versioned files for immutable batches and Python's SQLite for the
small records requiring transactions and uniqueness. One atomic pointer
publishes complete batches. A run owns one target, three forecasts and one
validation report. A separate outcome can be added once per prediction.
Readers derive status. The UI needs no SQL, exchange parameters or fitting logic.

This trades disk growth for replay. The ledger is append-only through the
application, without protection against someone editing local files directly.
A single local user owns the machine clock and files. Reconsider for remote
writers, retention constraints or simultaneous competing live models.
Verify with test_market_snapshot.py and test_ledger.py. Preserve the full
data/prototype directory when rolling back code. Never regenerate live history.

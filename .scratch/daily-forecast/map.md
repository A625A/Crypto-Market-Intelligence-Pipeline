# Daily forecast

## Notes

[01 · Local V0.1](issues/01-prototype.md) resolved. The operational check is
[02 · First close](issues/02-first-close.md). See [research](research.md) for
primary sources and independent daily news options.

## Decisions-so-far

Market-only, one saved batch per target, local files plus SQLite. Preserve
the 23:00 UTC news cutoff. No persistent jobs.

## Fog

Choose from the evidence, without a mandatory sequence.

- How consistently can we issue near 18:00 and reconcile due targets?
- Does a paired date-block analysis support any improvement over naive forecasts?
- Would a manual, permitted daily NewsAPI development trial build enough eligible dates?

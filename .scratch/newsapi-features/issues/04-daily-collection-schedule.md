# 04: Schedule daily collection (proposal)

**Status:** open. Nothing is installed or enabled.

**Blocked by:** 03, and Andy's approval

## Proposal

A macOS LaunchAgent runs `python -m src.extractors.newsapi` once a day from the
repository root, **starting at 22:30 UTC**. Snapshots stay in the ignored
`data/raw/newsapi/` directory.

- **Why 22:30:** ADR 0001 requires articles to be saved by 23:00 UTC. It suggests
  an initial 23:00 start, but notes that such a run normally misses that day's
  cutoff. 22:30 leaves room for retries and keeps the cutoff itself unchanged.
- **Local time:** launchd uses the Mac's clock, so convert 22:30 UTC. If the zone
  observes daylight saving, use the local time that is no later than 22:30 UTC
  all year.
- **Mac asleep:** the job runs on wake. If that is after 23:00 UTC, the snapshot
  belongs to the next day's window. If the Mac is off, the day is missing and its
  features stay blank.
- **Do not add automatic reruns:** a later success does not repair an earlier
  failed scan in the same window.
- **Monitoring:** exit code 1 means at least one asset was not collected fully.
  Send output to the ignored `logs/` directory.

## Secrets

Only `NEWSAPI_KEY`, read from the ignored root `.env`. Do not put it in the
LaunchAgent file, its arguments or the logs.

## Why not GitHub Actions

It runs without the Mac, but would need `NEWSAPI_KEY` as a repository secret plus
durable private storage and its credentials. This repository is public, so
snapshots must not be committed here. Scheduled jobs can also start late. The
pull-request test workflow needs no secret and should stay separate.

## Check before enabling

- [NewsAPI's terms](https://newsapi.org/terms) limit the Developer plan to
  development and testing, and exclude internal production use. Confirm that a
  daily run fits, or use a paid plan.
- Run one manual collection and inspect all three scan statuses.

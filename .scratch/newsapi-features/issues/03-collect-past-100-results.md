# 03: Collect scans with more than 100 results

**Status:** resolved

**Blocked by:** 02 (resolved)

## Problem

A refused second page made the scan `incomplete`, which correctly blanks that
asset's news features for the day. BTC returned 97 results on October 5, so
ordinary days can cross the 100-result page limit.

## Decision

Never request page 2. Repeat page 1 with `to` moved to one second after the
oldest article received. This replaces ticket 02's decision not to split
publication intervals. ADR 0001 is unchanged: publication bounds only shape the
search, `retrieved_at` still controls eligibility, and an unproven scan is still
incomplete.

Rejected alternatives: accepting the newest 100 as complete (breaks ADR 0001),
and shortening the lookback (fails again on a busy day and drops late articles).

## Provider limits checked 2026-12-23

- [Pricing](https://newsapi.org/pricing): Developer has 100 requests per day, a
  24-hour article delay and one month of history. Business has 250,000 requests
  per month and real-time articles.
- [Everything endpoint](https://newsapi.org/docs/endpoints/everything): 100
  results per page at most.
- The pages checked, including [errors](https://newsapi.org/docs/errors), do not
  document a refusal past 100 results. The design avoids depending on it.

The largest run is 3 assets x 10 requests = 30, within the Developer allowance.

## Known limitation

The September 29 legacy dump holds 99 articles for two of its three assets,
although thousands of results were reported. A full page can therefore arrive one
article short. Such a scan stays incomplete (`short_page`). How often this happens
with the current queries is unknown until a live scan exceeds 100 results.

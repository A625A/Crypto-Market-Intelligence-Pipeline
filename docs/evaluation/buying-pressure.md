# Does buying pressure help call the direction?

## Plan, written before looking at any result · 2026-12-24

In every trade, one side is in a hurry and accepts the other's price. Binance
records how much of a day's volume came from hurried buyers. If more of a day's
trading than usual was hurried buying, the rise might continue tomorrow, or it
might be used up. The model learns which, if either.

**What matters most: a fair comparison, year by year.** Last time a good 2023
hid a weak 2024, so each year now counts.

- **The clue, two numbers:** hurried buyers' share of the day's volume, and of
  the last 7 days' volume. Both are compared with the 30 days before, because
  the normal level shifts over the years.
- **Model:** the logistic regression that learns from all earlier days, refit
  every 30 days, scored with and without the clue on the same days.
- **Days:** 2019-01-01 to 2026-11-29, three coins, SOL from late 2020.
- **It helps only if all four are true:**
  1. The whole 95% range of the Brier improvement over the same model without
     the clue is above zero.
  2. The same holds against the simple guess, the share of up days so far.
  3. It has a better Brier score than the model without it in at least 6 of the 8 years.
  4. It calls more days right than always "up" or always "not up", whichever is better.
- **What a pass would mean:** these days have been scored before with other
  inputs, so a pass only earns the clue a final exam on days from 2026-12-23 on.

The plan above was committed before any score was seen, and did not change.

## Result: it does not help

7,992 coin-days, run once.

| | Brier score, lower is better | Days called right |
|---|---:|---:|
| Simple guess | 0.2501 | 50.8% |
| Same model without the clue | **0.2496** | **51.9%** |
| With buying pressure | 0.2500 | 51.2% |

| Rule | Result |
|---|---|
| Better than the model without it | **No.** 95% range -0.0010 to just below zero, so slightly worse |
| Better than the simple guess | **No.** 95% range -0.0009 to +0.0013 |
| Better in at least 6 of 8 years | **No.** 1 of 8, only 2026 |
| More days right than the simple guess | Yes, 51.2% against 50.8% |

| Days called right | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Simple guess | 50.3% | 55.9% | 53.7% | 53.5% | 50.1% | 52.1% | 50.2% | 51.1% |
| Without the clue | 51.5% | 54.5% | 51.6% | 51.5% | 55.3% | 51.3% | 50.1% | 49.4% |
| With buying pressure | 51.9% | 52.7% | 53.5% | 49.9% | 52.2% | 50.0% | 49.2% | 51.1% |

**A likely reason:** buying pressure partly repeats the day's price move, which
the model already has (correlation 0.41). What is left over looks like noise.

## What this means

- The clue has not earned a final exam, so days from 2026-12-23 on stay unused.
- Without any new clue, the model called 51.9% right over eight years. That is above
  50%, but it beat the simple guess in only 2 of the 8 years, so it is not a
  forecast to act on.
- Fear & Greed, news, longer history, trends, a different kind of model and
  buying pressure have now all failed to give a reliable up or down call from
  daily data. Move size is the forecast that works.
- Not tested: hourly prices, and buying pressure within the day.

## Was the plan right?

Yes on scoring each year. One year in eight showed at a glance what the overall
numbers only hinted at.

## Run it again

```bash
python -m src.extractors.binance_history
python -m src.buying_pressure
```

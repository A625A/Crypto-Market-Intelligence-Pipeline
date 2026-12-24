# Can more years of prices get the direction call above the simple guess?

## Plan, written before looking at any result · 2026-12-24

The direction model has learned from under two years of prices. Binance has
daily prices from August 2017 for BTC and ETH, and August 2020 for SOL.

**What matters most: keep some years untouched.** We try four recipes on the
practice years, pick one, and it gets a single try on the exam years. Without
that split, the best of four would partly be the luckiest of four.

| Years | Used for |
|---|---|
| August 2017 to 2018 | Learning only |
| 2019 to 2022 | Practice: compare the four recipes |
| 2023 to 2024-12-23 | Exam: one recipe, one try |

Nobody in this project has scored a model on any day before 2025. Each recipe is
refit every 30 days and only learns from days before the ones it is asked about.

**The four recipes**

1. **Two years:** the dashboard's model and its five price inputs, learning from
   the last 730 days. This is close to what we have now.
2. **All years:** the same model, learning from every earlier day.
3. **All years with trends:** adds each coin's return over the last 30 and 90 days.
4. **Trees with trends:** the same inputs in small decision trees, which can
   learn rules like "after a big fall in a calm month". Size limits are fixed in
   the code in advance.

**The simple guess to beat** says the share of up days so far as its chance,
every day. For days called right, it is the better of always "up" and always
"not up", picked with hindsight. That is harder to beat than 50%.

**Rules**

- **Practice:** the recipe with the lowest Brier score is picked. If it does not
  beat the simple guess there, the exam years stay unused for a better idea.
- **Exam:** it passes only if the whole 95% range of its Brier improvement over the
  simple guess is above zero, and it calls more days right than the simple guess.

The plan above was committed before any score was seen, and did not change.

## Practice, 2019 to 2022 (3,705 coin-days)

| | Brier score, lower is better | Days called right |
|---|---:|---:|
| Simple guess | 0.2500 | 51.4% |
| Two years | 0.2501 | 51.9% |
| **All years** | **0.2490** | 52.2% |
| All years with trends | 0.2495 | 52.0% |
| Trees with trends | 0.2519 | 52.6% |

"All years" had the lowest Brier score and beat the simple guess, so it went to
the exam. The trees called the most days right but were too sure of themselves,
which the Brier score punishes. Every range against the simple guess included zero.

## Exam, 2023 to 2024-12-23 (2,169 coin-days, run once)

| | Brier score | Days called right |
|---|---:|---:|
| Simple guess | 0.2500 | 51.1% |
| All years | 0.2494 | **52.6%** |

**It does not pass.** It was above 50% and above the simple guess, but the 95%
range of the Brier improvement runs from -0.0006 to +0.0023, which includes zero.

## Extra look, after the exam

These numbers were not in the plan, so they explain the result and prove nothing.

| All years recipe | Days called right | Simple guess |
|---|---:|---:|
| 2023 | 54.5% | 50.1% |
| 2024 to 12-23 | 50.6% | 52.1% |
| 2025-10-14 to 2026-09-16 | 46.6% | 51.8% |

The edge was in 2023 and then faded. On the most recent days, which this project
had already used before, the recipe did a little better than learning from two
years (45.8%) but worse than the simple guess. A pattern that comes and goes
like this can't be relied on for tomorrow.

## Are old years too old, or are the settings wrong?

Andy asked both after the exam had been run, so this is also an extra look. Each
row is the same model on the same days, with only one thing changed.

**How far back it learns.** Brier score first, then days called right.

| Learns from | 2019 to 2022 | 2023 to 2024 | 2025-10 to 2026-09 |
|---|---:|---:|---:|
| Last 6 months | 0.2539, 52.2% | 0.2544, 50.2% | 0.2595, 47.0% |
| Last year | 0.2508, 53.0% | 0.2514, 50.9% | 0.2529, **48.5%** |
| Last 2 years | 0.2501, 51.9% | 0.2507, 51.1% | 0.2526, 45.8% |
| All years | **0.2490**, 52.2% | **0.2494**, 52.6% | **0.2519**, 46.6% |

Learning only from recent days made the stated chances worse in every period.
With little data the model mistakes noise for a pattern. On the latest days one
year did call slightly more days right than all years, but no row beat the
simple guess's 51.8% there. So old years are not the problem, and they are not the cure.

**How strongly the weights are held back.** Setting this from very strong to
almost none moved the Brier score by 0.0012 at most in any period. On the latest
days, the best setting called 48.0% right. The trees, with a very different
kind of weights, did not beat the simple guess in practice either. Tuning cannot
add information that the inputs don't have.

**That leaves the inputs.** The daily Binance candles already hold one we have not
used: how much of each day's volume came from buyers taking the asking price
(`taker_buy_base_asset_volume`), a measure of buying pressure. The same archive
also has hourly candles. Neither has been tested here.

## What this means

- The dashboard keeps its model. More history helped slightly in all three
  periods compared above, but never clearly enough to call it a working forecast.
- The exam years are now used. A new direction idea needs days nobody has
  looked at, which now means days after 2026-12-22.
- More recipes on the same five inputs and years would mostly find luck. A better
  use of time is a new input, such as buying pressure, with its own plan.

## Was the plan right?

Yes on the untouched years. In practice alone, 52% looked like a small win, and
the exam's average hid a good year followed by a weak one. Next time, scoring each
year separately should be part of the rule from the start.

## Run it again

```bash
python -m src.extractors.binance_history
python -m src.longer_history
```

Prices come from [Binance's public archive](https://data.binance.vision/), and
each file is checked against Binance's checksum.

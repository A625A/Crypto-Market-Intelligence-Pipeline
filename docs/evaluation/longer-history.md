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

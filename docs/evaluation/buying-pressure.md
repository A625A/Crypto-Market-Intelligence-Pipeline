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

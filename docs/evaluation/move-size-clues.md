# Do the VIX and Fear & Greed improve the move size guess?

## Plan, written before looking at any result · 2026-12-25

The move size guess is the average of a coin's last 7 moves. The combined dataset
holds two numbers about how nervous people are: the VIX for the stock market, and
Fear & Greed for crypto. Nervous days might come before bigger moves.

**What matters most: a fair comparison.** A model with the clues could win only
because it is a model, and not because of the clues. So three guesses are scored
on the same days:

| Guess | What it uses |
|---|---|
| A. Dashboard | The average of the last 7 moves |
| B. Small model | That same average, and nothing else |
| C. Small model with clues | That average, the VIX and Fear & Greed |

- **Clues, two numbers:** the VIX close, and the Fear & Greed value. The VIX comes
  from the macro table, which only shows a value the day after it was published.
- **Model:** the ridge regression the dashboard uses for returns, with the same
  settings, learning all three coins together. Refit every 30 days on earlier days
  only, after a first 270 days.
- **Score:** the average miss, in percentage points, as in the
  [final exam](final-exam.md). Each day counts once, because the coins move together.
- **The clues help only if both are true:** the whole 95% range of C's improvement
  is above zero against B, and also against A.
- **Days:** only days before 2026-09-18. One run, and nothing changes afterwards.
- **A pass is not enough to reach the dashboard.** These days have been scored
  before with other inputs, so a pass earns one more test on days from 2026-12-23 on.

**Andy's bet:** C will beat A. Andy also explained why B is there: it is the
control group.

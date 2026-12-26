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

The plan above was committed before the test was run, and it did not change.

## Result: they do not help · 2026-12-25

332 days (996 coin-days), run once, using market snapshot
`51eb4e84fe3046b5bd85bd7da5849358` and the VIX and Fear & Greed values saved on
2026-09-18.

| Guess | Average miss, lower is better |
|---|---:|
| **A. Last 7 moves** | **1.50 points** |
| B. Small model, no clues | 1.52 points |
| C. Small model with clues | 1.55 points |

| Rule | 95% range of C's improvement | Passed |
|---|---:|---|
| C beats B, so the clues add something | -0.05 to just below zero points | **No** |
| C beats A, so it is worth using | -0.10 to +0.02 points | **No** |

## What this means

- The clues made the model slightly worse. They gave it more ways to learn noise.
- The model without clues did not beat the plain average either. The simplest
  guess is still the best one we have, so the dashboard does not change.
- The clues have not earned a second test, so days from 2026-12-23 on stay unused.
- Not tested: whether the clues help in other years. Only two years of them are saved.

## Was the plan right?

Yes on the control group. It shows that the clues themselves added nothing, not
only that this model lost. Andy bet that C would win, and it came last.

## Run it again

```bash
python -m src.move_size_clues
```

It needs a market snapshot, `macro_features.parquet` and `fear_greed_clean.csv`.
The 95% ranges come from resampling 14-day blocks.

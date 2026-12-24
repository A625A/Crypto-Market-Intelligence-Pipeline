# Do news or Fear & Greed help call the direction?

## Plan, written before looking at any result · 2026-12-24

**What matters most: a fair comparison.** The same model is scored on the same
days twice, once with prices only and once with the new signal added. Any
difference then comes from the signal and nothing else.

- **Signal:** the Fear & Greed value and its change over 7 days. Two numbers,
  picked in advance, because trying many and keeping the best finds luck.
- **Model:** the dashboard's own logistic regression, refit every 30 days on
  earlier days only, after a first 270 days of training.
- **Score:** Brier score, the squared gap between the stated chance and what
  happened. Lower is better, and always saying 50% scores 0.25.
- **It helps only if both are true:** the whole 95% range of the improvement is
  above zero, and the score with the signal beats always saying 50%.
- **Held out:** days from 2026-09-18 on are not used.

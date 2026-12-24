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

The plan above was committed before the test was run, and it did not change.

## Fear & Greed: no help

Scored on 338 days (1,014 coin-days, 2025-10-14 to 2026-09-16), using market
snapshot `51eb4e84fe3046b5bd85bd7da5849358` and Fear & Greed values saved on
2026-09-18.

| | Prices only | With Fear & Greed | Simple answer |
|---|---:|---:|---:|
| Brier score, lower is better | 0.2522 | 0.2527 | 0.2500, always 50% |
| Days called right | 47% | 49% | 52%, always "not up" |

Adding it made the score worse by 0.0005. The 95% range of the improvement runs
from -0.0022 to +0.0009, so it includes zero, and the forecast still loses to
always saying 50%. It fails both parts of the rule.

The 2 points gained in days called right are not a reason to keep it: 49% is
still below the 52% from always answering "not up".

One likely reason is that Fear & Greed mostly repeats what the model already
sees. Its weekly change moves together with each coin's weekly return
(correlation 0.56 to 0.68).

This rules out more than a small gain from these two numbers in this model and
period. It does not rule out a different use of the index.

## News: cannot be tested yet

The saved articles come from two downloads and were published on 2026-09-27 to
09-29 and 2026-10-02 to 10-04. The test needs more than 270 days of training
history, and all of these days fall in the held-out period.

Old articles cannot fill the gap, because a forecast may only use news we can
show we had that day ([ADR 0001](../adr/0001-separate-predictive-and-exploratory-news.md)).
So the history has to be collected daily from now on. `score_signal` can judge
it later by the same rules, once the final test is done and `HOLDOUT_START` moves.

## Was the plan right?

Yes on the fair comparison: the prices-only score came out the same as in
[move-size.md](move-size.md), so the only new thing measured was the signal. The
plan missed one thing: it did not check first whether the news history was long
enough, which would have settled that half without any code.

## Run it again

After refreshing prices and building the clean Fear & Greed file:

```bash
python -m src.direction_signal
```

A new download covers different days, so the numbers will differ slightly.

# Second test: old news from a public archive

## Plan, written before looking at any result · 2026-12-24

Andy asked why old news couldn't replace the wait. It can. What a fair test needs
is proof that an article was out that day, not that we downloaded it ourselves.

- **Source:** the [GDELT Project](https://www.gdeltproject.org/), a free archive
  that scans online news worldwide every 15 minutes and stamps each article with
  the time it was seen. Nobody has to trust a publisher's own date.
- **What matters most:** a day's row may only hold articles seen by the end of
  that UTC day.
- **Signal:** two numbers for the whole crypto market, compared with the average
  of the 7 days before: the tone of crypto articles, and their share of all
  articles. In words: is the news better, or louder, than usual?
- **Which articles:** those GDELT tags `ECON_BITCOIN`. Articles naming ethereum
  or solana in their link are too few for separate numbers (0 to 10 a day in a
  sample of six days, checked before any scoring).
- **Everything else is unchanged:** same model, days, score, pass rule and
  held-out period as above.
- **Second try, higher bar for belief:** each extra signal tried on the same days
  raises the chance of a lucky pass. A pass here would be a reason to run the
  final test on the held-out days, not a proven edge.

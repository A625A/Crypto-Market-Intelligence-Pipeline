# Which daily numbers can we trust? · 2026-12-24

Snapshot `51eb4e84fe3046b5bd85bd7da5849358`, days before 2026-09-18 only.
Later days are held out for one final test and were not used.

## The move size labels work

Each label from `predict_move_size` was compared with the real next day, on
732 coin-days (2026-01-16 to 2026-09-16) with a full year of history behind them.

| Label | Days | Next move, average | Next day in the coin's top third | In its bottom third |
|---|---:|---:|---:|---:|
| Low | 65 | 1.7% | 12% | 62% |
| Mid | 501 | 1.9% | 26% | 36% |
| High | 166 | 2.9% | 46% | 24% |

"Bet less" on a high label rests on the last row: the next move was about one
point larger than on other days (95% range 0.2 to 1.9 points).

The three labels are not equally common, and that is fine. A week that is calm
on average is rare, and the label says so. Low and mid look alike on the average,
which a few huge days pull around, but calm days followed "low" more often
(95% range for the gap 6 to 34 points). More than half of the low
days (35 of 65) fall in August, so treat it as the weakest of the three.

## The chance of going up is close to a coin flip

The dashboard's model was refit every 30 days and asked about the next 30, for
1,014 coin-days up to 2026-09-16.

| | Model | Always 50% |
|---|---:|---:|
| Brier score, lower is better | 0.2522 | 0.2500 |

It called 47% of days right. Always answering "not up" would have got 52%. When
it said just over half (51.5% on average), the price rose 44% of the time.

So there is no reward side to act on yet. Expected growth is the chance and the
size combined, and with a chance near 50% it is close to zero, so the dashboard
does not show it as a new number.

Ranges come from resampling 14-day blocks, because neighboring days and the
three coins move together.

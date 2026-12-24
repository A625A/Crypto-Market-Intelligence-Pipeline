# Does "bet less" on high days help? · 2026-12-24

**What matters most: a fair comparison.** Betting less loses less in any falling
market, even with useless labels. So "half on high days" is also compared with a
smaller bet every day that puts the same money at risk on average.

A bet means owning $100 of each coin for one day. There is no working up-or-down
forecast to follow, so the bet always wins when the price rises. No real money.

## Result

244 days (2026-01-17 to 2026-09-17), three coins, snapshot
`51eb4e84fe3046b5bd85bd7da5849358`. Days from 2026-09-18 are held out and unused.

| Dollars, all coins together | Same bet | Half on high days | Smaller bet, $88.66 |
|---|---:|---:|---:|
| Worst day | -43.93 | -22.50 | -38.95 |
| Best day | +36.77 | +35.40 | +32.60 |
| Biggest drop from a high point | -179.53 | -145.69 | -159.17 |
| Typical daily swing | 8.80 | 7.24 | 7.80 |
| Total | -52.95 | -39.15 | -46.94 |

## What it means

- **Risk went down.** The typical daily swing was 18% smaller than with the same
  bet. About 11 points of that come from simply betting less on average. The
  labels add the rest: 7% less swing than the smaller bet.
- **That extra 7% is promising, not proven.** Its 95% range runs from 17% less
  swing to 1% more. Sliding the labels to the wrong dates did as well only 3%
  of the time.
- **The worst day is mostly one day.** On 2026-02-05 all three coins fell 14% to
  15%, and all three were labeled high. Without that day the worst day would be
  -26.20 with the same bet and -21.96 with half on high days.
- **The total says little.** Every version lost money because prices fell. Wrong
  dates ended with at least as much money 34% of the time. In a rising market,
  betting less would also cost gains.

Fees are left out. At 0.1% per trade, the 42 changes of bet size would add about $2.

## Rule for the final test

The result is in [final-exam.md](final-exam.md): a weak pass, close to a tie.

Written before looking at any held-out day: "half on high days" passes if its
typical daily swing is smaller than the smaller bet's. The half and the 7 days
stay as they are.

Run it again with `python -m src.paper_bets`. It uses the latest saved prices, so
the start date can move with the snapshot. The 95% range comes from resampling
14-day blocks, because nearby days are alike.

# Final exam: days kept aside since 2026-09-18

## Rules, saved before running the exam

**What matters most: one try.** Nothing is changed after seeing the scores,
whatever they say.

- **Days:** 2026-09-18 to 2026-12-22, 96 days and three coins, from snapshot
  `0a4aaaf9540a47d59c4f5d4928d078b9`. Earlier days only serve as history.
- **Move size passes** if the 7-day average misses by less, on average, than
  guessing the same size as today.
- **"Bet less" passes** if betting half after a "high" label gives a smaller
  typical daily swing than a plain smaller bet with the same average.
- 96 days is short, so each result also gets a 95% range. The range does not
  decide the pass, but a pass whose range includes zero is reported as weak.

**These days were not completely unseen.** On the first evening, before this
rule existed, the labels were checked against the next day's move on a year of
prices that included them, and the direction model has been scored on some of
them. The 7 days, the three groups and the half bet were not chosen from that.

## Result · 2026-12-24

Run once, after the rules above were committed.

| Move size, average miss | Ours, last 7 days | Same as today | Verdict |
|---|---:|---:|---|
| 96 days, three coins | 1.73 points | 2.14 points | **Pass** |

Ours is 19% closer. The gap is 0.41 points (95% range 0.21 to 0.54), so it
stays clear of zero. On the earlier days it was 22% closer.

| Dollars, all coins together | Same bet | Half on high days | Smaller bet, $81.77 |
|---|---:|---:|---:|
| Typical daily swing | 9.30 | 7.54 | 7.60 |
| Worst day | -42.52 | -35.56 | -34.77 |
| Biggest drop from a high point | -207.58 | -180.89 | -169.74 |
| Total | -128.48 | -111.50 | -105.06 |

**"Bet less" passes the rule, but it is a weak pass, close to a tie.** The swing
was only 0.8% smaller than the plain smaller bet's (95% range: 10% smaller to 6%
larger). Labels slid to the wrong dates did as well 26% of the time. The plain
smaller bet also had a better worst day, a smaller drop and a smaller loss.

## What we can claim

- We can guess how big tomorrow's move will be better than "same as today".
- Betting half on high days made the swing 19% smaller than the same bet, but
  nearly all of that came from betting less overall, not from picking the days.
  The 7% edge seen on earlier days did not hold up.
- These days are now used. A new idea needs new days for its own exam.

Run it again with `python -m src.final_exam` on a machine that holds the snapshot.
The 95% ranges come from resampling 14-day blocks.

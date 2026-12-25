# An honest 80% price range for tomorrow's close

## Plan, saved before looking at the exam years · 2026-12-24

**What matters most: the stated chance is true.** If the dashboard says 80%, about
8 in 10 closes must land inside. It must hold on calm days and on wild days too,
because a range can be right on average and still be wrong when it counts.

**How the range is made**, one coin at a time, using only closed days:

1. **Typical move:** halfway between the average move of the last 7 days (our move
   size) and the average move of the past year.
2. **Stretch:** how many typical moves were needed to cover 80% of the last 300 days.
3. **Range:** the last close, plus and minus typical move times stretch.

It is the same distance up and down, because we found nothing that calls direction.

**Why not the 7-day size alone?** On the practice years (June 2019 to 2022, 2,801
coin-days) four ways were compared. All landed close to 80% overall, but:

| Typical move from | Inside | On calm days | On wild days | Score, lower is better |
|---|---:|---:|---:|---:|
| Last 7 days alone | 79.8% | 74.4% | 88.0% | 0.1674 |
| Last 30 days | 80.5% | 81.0% | 79.8% | 0.1630 |
| Same width whatever happened lately | 80.9% | 84.9% | 74.9% | 0.1648 |
| **Half 7 days, half year** | 80.5% | 80.2% | 81.0% | **0.1617** |

One week overreacts, one year reacts too slowly, and half of each fixes both. A calm
day is one where the last 7 days moved less than the past year on average.

The score (interval score) is the width of the range, plus ten times the distance
by which the close missed it. So a range can't win by being very wide.

**Exam:** 2023-01-01 to 2026-11-30, one try, nothing changed afterwards. It passes
only if all three are true:

- 77% to 83% of closes land inside.
- On calm days and on wild days, 75% to 85% land inside.
- Its score is lower than the "same width" range's.

**What was seen before:** move sizes on 2026 days were already looked at in the
[final exam](final-exam.md), and direction models were scored on 2023 to 2026. No
price range was ever tried on these years.

## Exam result: pass · 2026-12-24

Run once, after the plan and the code above were committed. 4,290 coin-days on
1,430 dates.

| | Inside | Calm days | Wild days | Average width | Score, lower is better |
|---|---:|---:|---:|---:|---:|
| **Our range** | **80.0%** | 79.0% | 81.7% | 7.5% | **0.1210** |
| Same width | 81.4% | 84.4% | 76.0% | 7.8% | 0.1225 |

All three rules are met. The 95% range for "inside" is 78.3% to 81.5%.

| | BTC | ETH | SOL | 2023 | 2024 | 2025 | 2026, to November |
|---|---:|---:|---:|---:|---:|---:|---:|
| Inside | 79.7% | 80.3% | 80.0% | 78.9% | 79.6% | 80.6% | 80.9% |

**What this does and does not show**

- The stated 80% was true for every coin and every year, within about a point.
- The gain over the "same width" range is small: its score is 1.2% better (95%
  range 0.1% to 2.4%). The clearer win is that ours holds on calm and wild days.
- One close in five still lands outside, sometimes far outside in a crash. The
  range says how often, not how bad.
- It says nothing about up or down.

Rebuild it with `python -m src.extractors.binance_history`, then
`python -m src.range_exam`. The 95% ranges come from resampling 14-day blocks.

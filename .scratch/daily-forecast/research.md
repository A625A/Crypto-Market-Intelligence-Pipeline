# Daily forecast design and prospective news collection

**Recommendation** — Keep V0.1 market-only. Test news collection separately and
manually in development before considering a local schedule. This review made
no API calls, enabled no jobs and purchased no services.

## Simple ML interfaces

[Ousterhout's book excerpt, §6.1](https://web.stanford.edu/~ouster/cgi-bin/aposd2ndEdExtract.pdf#page=4)
argues for generalizing across current uses. His [Stanford CS 190 notes](https://web.stanford.edu/~ouster/cgi-bin/cs190-winter18/lecture.php?topic=modularDesign)
describe deep modules that hide implementation decisions while making constraints
and side effects clear. Apply both ideas to three operations shared across BTC,
ETH and SOL. Refresh validates closed UTC candles. Issue owns feature preparation,
training with known outcomes and immutable forecast storage. Evaluate matches
stored forecasts to realized closes without refitting. Show the forecast date,
issuance time and missing outcomes to users. Keep file formats and fitting steps
inside those operations.

## News cost and coverage

[NewsAPI pricing](https://newsapi.org/pricing) lists Developer at $0 for
development and testing only, with a 24-hour delay, one month of history,
100 requests/day and no uptime guarantee. Business lists real-time access at
$449/month billed monthly. [Terms](https://newsapi.org/terms) exclude even
internal staging and production from Developer and restrict redistribution.
Keep snapshots private and confirm permitted use before any operational rollout.

The [collector](../../src/extractors/newsapi.py) searches three days and caps
each run at 3 assets × 10 requests including retries. Each [Everything page](https://newsapi.org/docs/endpoints/everything)
holds at most 100 results. Check for three snapshots, successful scans and exit
code zero. A missing or partial scan leaves coverage incomplete even if it
returned some articles. Keep the key in the ignored local environment file,
outside arguments, scheduler configuration and logs.

| Option | Incremental scheduling cost | Operational trade-off |
| --- | --- | --- |
| Manual local run | $0 on existing Mac | Easiest trial. A person must run and check it daily. |
| macOS LaunchAgent | $0 on existing Mac | Preferred local automation if [logged in](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/CreatingLaunchdJobs.html). [StartCalendarInterval](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/ScheduledJobs.html) catches up on wake but skips power-off. Verify local time against UTC and review failures daily. |
| Hosted GitHub Actions | [Plan allowance, then possible charges](https://docs.github.com/en/billing/reference/product-usage-included) | Independent of Mac uptime. Needs a hosted secret and durable private storage. [Jobs can be delayed or dropped](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows). |

Under [ADR 0001](../../docs/adr/0001-separate-predictive-and-exploratory-news.md),
the initial 23:00 UTC start usually misses that day's 23:00 UTC news cutoff.
A version first saved at 23:01 qualifies no earlier than the next day's cutoff.
For same-day eligibility, consider an earlier start while preserving the cutoff.
Never backdate availability from publication, the advertised delay or a missed run.

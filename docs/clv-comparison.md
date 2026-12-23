# CLV comparison, 2026-12-23

**VERIFIED historical prices, UNPROVEN superiority.** This supersedes the
coverage and historical ranking in [the pilot](clv-pilot.md). Its frozen
12-rule prospective test remains unchanged. No new test matches were found.
All results below use the same previously examined Dec 20–21 fixtures.

## What changed

We used the decision's official closing price, verified independently against
closing_lines, the exact T-10 snapshot and original Kambi payload. The pilot
also required a published V6 forecast *at close*. That extra condition discarded
six corner directions with valid prices. It also misses two shots-on-target
and six total-shot prices. No forecast at close is needed to measure price
movement. An in-domain decision forecast is still required. No out-of-domain
score, fallback, interpolated price, grade or return enters these results.

The new sample covers 354/354 corner directions, 57/57 shots on target and
57/57 total shots. Each had an exact later price with identical event, kickoff,
offer, statistic, period, team scope, line and direction. The database audit
checked hashes, timestamps and market mapping against 60, 60 and 57 receipts
respectively (overlapping). Earlier same-line prices existed on 336, 46 and
40 sides. Missing early movement gets zero as in the pilot. The shot panels
only contain over selections because that is the common model domain.

The T-30 quote and all ranked forecasts must be available by T-20. Each match
has one common decision time using the latest required prediction, including
the journal receipt for JS scores. The decision stage excludes closing rows
and removes closing prices from earlier rows. Two different offers per match,
no substitution. CLV is 100 × (decision odds / T-10 odds − 1). The reference
price is a captured quote and does not guarantee execution. The raw sample
of 33 official fixtures also includes 13 in August without matching in-domain
T-30 ML corner forecasts. The newer main commits verify the Dec 26 fixture
only at T-3 days and describe an unfinished training correction (125).
Neither provides independent closing evidence.

## Results

Each column is a separate comparison. Every rule in the same column can
choose from the same offers on the same fixtures, 40/40 verified choices
across 20 matches. The pooled run uses the five common models. Consensus
takes the median score of V2, V4 and V6 here. The original corner-only
consensus including 078 also scored −0.4877%.

| Ranking | All three markets | Corners | Both shot markets |
|---|---:|---:|---:|
| Fixed key order | +0.7298% | +0.7298% | +0.3133% |
| Highest price | +0.5432% | +0.0337% | +0.7974% |
| Largest price increase | +0.2159% | +0.2608% | +0.2325% |
| Largest price decrease | +0.0131% | −0.4405% | +0.5920% |
| Seeded order | −0.0328% | −0.1499% | +0.4004% |
| Lowest price | −0.2128% | −0.2128% | +0.5133% |
| V2, V3 each | −0.2811% | −0.0445% | +0.0630% |
| V4 | −0.4032% | −0.5547% | +0.0232% |
| V5 | −0.2842% | −0.0197% | +0.1042% |
| V6 | −0.5209% | −0.6758% | +0.2131% |
| Consensus | −0.3931% | −0.4877% | +0.2131% |

Fixed sorting by statistic, scope, period, line and direction chose away
corner overs in every match. First half 20 times, second half 19 and full
match once. 15 beat close, 22 tied, three lost. Deleting any one match left
at least +0.4441%. The difference versus the price-increase rule was +0.4691
percentage points (descriptive 95% match bootstrap −0.0142 to +1.0318).

Across 5,664 JS records, all 16 registry formulas were available on the same
354 corner sides. Both league-average variants returned zero on every side,
so their +0.7298% is exactly the tie-break. Among varying JS scores,
OptaRank led at +0.1701%, followed by OptaCombined +0.1649% and Multifactor
+0.1229%. 078 scored −0.3743%. The 079 model covered only nine T-30 sides
and 097 was unavailable at that checkpoint. The scripts print every row.

Among shots the highest-price rule won historically, with 10 positive, 24
unchanged and six negative observations. Its difference versus V6 was
+0.5843 pp (−0.2409 to +1.5850) and versus momentum +0.2055 pp (−0.3585 to
+0.7701). On total shots alone even the seeded order reached +0.8428% on
38 picks across 19 matches. The estimates are selected from multiple panels
on just two days. The intervals use 5,000 paired fixture draws, seed 2312,
and do not correct for this search. No panel establishes a winner.

## Recommendation and next evidence

Keep the original [forward protocol](clv-pilot.md#locked-next-test-no-live-actions)
for price increases. Add two separately reported shadow controls, fixed order
and highest price on shots. No promotion from these exploratory results.
For a direct comparison, use the first 300 **new** eligible fixtures over at
least 30 match days where all three rules can choose two distinct offers.
Lock the corner rules on the original corner panel and shot control on the
two shot markets. Also run the same 12 pooled rankings above on their common
panel, with fixed order as the prespecified pooled challenger. Keep this
separate from the original corner test. Log all skipped matches and require
at least 50% eligibility among scheduled fixtures with two-sided T-30 corners.
Store decisions and quote receipts before T-20, verify later raw T-10 odds,
require 570/600 exact closes per rule and 270 jointly complete fixtures.
Apply the original day-cluster gate separately to the pooled family, controlling
both families together at 0.05/24 for a combined claim. The shot-only leader
remains exploratory. Report missing-price sensitivity and stop without a
winner if any coverage or uncertainty gate fails. No forward observations
have been credited. The new raw audit is historical and no scheduler was added.

## Replay

From repository root, Python 3.13 and PyMongo. The first three commands
populate absent local inputs. Use an empty cache on a fresh checkout. The
database steps require read access to ullebets_v2 via MONGODB_URI. No
credentials or private records are committed. The scripts reject changed
hashes. The API can change after the pilot, so preserve existing pinned files.

~~~sh
python scripts/offline_v2/clv_pilot.py --fetch --freeze data/v2/clv/pilot.json
python scripts/offline_v2/clv_markets.py --audit
python scripts/offline_v2/clv_controls.py --capture
python scripts/offline_v2/clv_markets.py
python scripts/offline_v2/clv_controls.py
python -m unittest discover -s scripts/offline_v2 -p 'test_clv*.py'
~~~

The original pilot command reproduces its narrower published-forecast
intersection for provenance. Use the last two analysis commands for current
historical comparisons. A second read reproduced the official panel and all
JS records. The test suite requires local pins and skips absent fixtures.

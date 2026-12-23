# Closing line comparison, 2026-12-23

> See [the extended comparison](clv-comparison.md) for updated closing coverage and rankings.

**PARTIAL historical test. Forward advantage UNPROVEN.** Carry reversal
forward as the single challenger. The pilot has only two match days, and
the rule was chosen after comparing results. No live actions.

## Cohort and verification

All 21 dashboard fixtures on Stockholm dates Dec 20 through 22. Twenty had
joint in-domain corners forecasts across V2–V6 and 078. One lacked forecast
history. The V2 database had 2,608 official lines on 33 fixtures before
Dec 23 UTC. The other 13 were in August with no qualifying T-30 corner
formula observations. No new official fixture after Dec 21. The older
22-fixture report used a different snapshot and population.

Use fingerprint-linked in-domain forecast histories, excluding the 2,110
source errors at every checkpoint. No outcomes, post-match team statistics
or imputed closes. Existing models summarize team, scope and price information
available at prediction and inherit limitations in their original training.
Corners allow two-sided comparisons with 078. Shots had sparse one-sided
overlap with 079 and 097 was absent at T-30. This does not rank all markets
or the legacy JS formulas.

Each rule uses the same prices at T-30 with all forecasts available by T-20,
two distinct offers per fixture, lexicographic ties. The recorded quote
does not prove execution at prediction. Rank each model by probability times
odds minus one with no positive threshold. Consensus uses the median score of
V2, V4, V6 and 078. Momentum uses earlier odds / current odds minus one.
Reversal negates it, preferring the largest relative price rises. Unchanged
or missing history scores zero. T-2h is the checkpoint label and can be
earlier than two hours. Random uses deterministic SHA-256 order.
Select before joining closes. No replacements.

CLV = 100 × (quoted decimal odds / official decimal odds − 1). Require the
same event, kickoff, offer, scope, statistic, period, line and direction,
strictly later official T-10 before kickoff. Sixty Kambi receipts passed hash
and market remapping checks. 336 earlier sides, 354 at decision and 348
exact later quotes. Missing lines stay in coverage denominators. No fallback.
The final column uses only fixtures with both choices observed for all rules.

| Rule | Closed / 40 | Mean CLV | Common 17 fixtures, 34 choices |
|---|---:|---:|---:|
| Reversal | 40 | +0.2608% | +0.4104% |
| Highest odds | 37 | +0.1780% | +0.1056% |
| V5 | 39 | +0.0360% | +0.2452% |
| V2, V3 each | 39 | +0.0106% | +0.2452% |
| Random | 39 | −0.2061% | −0.3345% |
| Favorite | 37 | −0.3399% | −0.2220% |
| 078 | 40 | −0.3743% | −0.1998% |
| Consensus | 38 | −0.3756% | −0.2932% |
| Momentum | 40 | −0.4405% | −0.5384% |
| V4 | 38 | −0.4461% | −0.2626% |
| V6 | 38 | −0.5735% | −0.4050% |

Reversal had 8 positive, 28 flat and 4 negative prices. Worst mean after
deleting one fixture +0.1360%. On 19 mutually complete fixtures against
V5 the difference was +0.2568 percentage points, descriptive 95% match
bootstrap interval −0.3451 to +0.9698 (5,000 draws, seed 2312). No adjustment
for choosing the best rule here. Two match days cannot resolve day effects.

## Reproduction

Python 3.13.16. From the repository root, with local files under ignored
data/v2/clv. First command only for a fresh cache. If upstream data change,
preserve the new result separately. The default replay checks SHA-256
4efbf0a487aaaaac35a3041d5e89e7abc30bfa7ea84d3a2b77cafbb21eaff159.

~~~sh
python scripts/offline_v2/clv_pilot.py --fetch --freeze data/v2/clv/pilot.json
python scripts/offline_v2/clv_pilot.py
python scripts/offline_v2/clv_pilot.py --lock data/v2/clv/decisions.json
python scripts/offline_v2/test_clv_pilot.py
python scripts/offline_v2/audit_clv_pilot.py
~~~

Only the last command needs read-only MONGODB_URI and PyMongo. It checks
the historical pilot against ullebets_v2. Implementation references include
[Python HTTP](https://docs.python.org/3.13/library/urllib.request.html),
[resampling](https://docs.python.org/3.13/library/random.html) and
[PyMongo reads](https://www.mongodb.com/docs/languages/python/pymongo-driver/current/crud/query/find/).

## Locked next test, no live actions

First 300 consecutive eligible fixtures with new match IDs and first
observations after this protocol, at least 30 separate match days.
Exclude all development fixtures. Log all scheduled fixtures and reasons for
skips. Require eligible forecasts for at least half the fixtures with T-30
two-sided corners. Freeze the same 12 rules above and two offers each before
T-20, including a timestamped receipt and a fresh check of the actual price.
No retries with later prices. Use a fresh cache per capture, --dates YYYY-MM-DD
and --lock for pre-close output. Store its digest externally before closing.
Reconcile those choices with later official receipts in a separate pass.
The historical lock demonstration alone is not evidence of prospective timing.

Require 600 choices per rule, at least 570 exact closes each and at least
270 joint complete fixtures. Report coverage and missing-price sensitivity.
One evaluation at the end. Require positive mean reversal CLV and positive
paired differences vs all 11 controls on common fixtures, with lower one-sided
day-cluster bootstrap bounds above zero (100,000 draws, seed 2312, Bonferroni
0.05/12). If coverage, timing, sensitivity or precision fails, no winner.
These are proposed volume and evidence thresholds, not a power guarantee.
No collection job, bet, policy update or model deployment was initiated.

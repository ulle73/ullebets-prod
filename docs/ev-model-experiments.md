# Ullebets V2 EV Model Experiments

This log records every material offline model experiment, including failed
experiments. A model is not eligible for forward use merely because its
historical ROI is positive.

## 139 — Actual age of the histories behind 138, 2026-12-23

Before diagnosis. 108 synthetically removed 40 days and 115 learned
workload proxies. Here reconstruct the actual ten-game profiles in
134 and 136 on 137 opening forecasts. Check all twelve historical
features and the latest usable release against saved rows. Use
089 full counts with the 136 three-hour release proxy only for the
older sample. Use the July floor plus 091 exact releases for 134.
Never use an outcome to determine a team's history eligibility.

Summarize fixture means of the two teams' newest kickoff age,
90-day half-life weighted kickoff age, number of games and number
under 40 days, all relative to the UTC quote day. Also count matches
with ten games per side and those with no game under 40 days for
at least one side. Show all openings including missing grades, and
the exact joint cells and weights of 138 for graded comparisons.
Count recent observations, not scheduled matches or physical rest.
No new predictions, filters, return estimate or causal inference.

### 139 result — VERIFIED profiles, causal effect UNPROVEN

Protocol c465a6a. All twelve saved features and latest release on
1,140 earlier and 561 V2 prices matched within 7.11e-15. Ages in
days. Means in the joint sample use the 138 weights. Counts of
complete or stale fixtures in the last columns are unweighted.

| Sample | Matches | Mean games per side | Newest | Weighted age | Games under 40 days | Both ten | At least one stale side |
|---|---:|---:|---:|---:|---:|---:|---:|
| Earlier | 380 | 10 | 5.32 | 35.24 | 5.27 | 380 | 0 |
| V2 | 187 | 9.89 | 11.76 | 61.86 | 3.05 | 174 | 19 |
| Earlier joint | 242 | 10 | 5.95 | 36.74 | 5.21 | 242 | 0 |
| V2 joint | 136 | 9.84 | 6.57 | 58.46 | 3.41 | 127 | 0 |

Similar last-game ages in comparable groups conceal much older
remaining observations. Count alone misses this change. This does
not identify missing matches, their outcomes or the cause of drift.

## 138 — Standardize league and timing on fixed shot forecasts, 2026-12-23

Before diagnosis. Can differences in league and opening time mix
account for the decline in total-shot Brier gain from 136 to 134?
Unlike 117, never change the opening definition. Use the existing
137 first samples only. Average over home, away and total per match.
Require all three scopes and a single league and lead-time bin per
match, report exclusions and ungraded matches. Use 117 windows in
hours [0.25, 50/60), [1,6), [6,18), [18,36), [36,60), [60,84).
Keep unassigned times in the unadjusted comparison only.

Report unadjusted results and three standardizations by league,
time and both together. Weight each shared cell in both samples
by the smaller graded fixture count there. Within a cell weight
each graded fixture equally. Report counts before and after grading,
shared cells, summed minimum counts and effective sample sizes.
Decompose the original difference in mean Brier gain versus price
into loss of support, change of weights and within-cell contrast.
Check the gain versus intercept on the same weights. Coverage is
itself an outcome of interest. Small or empty overlap does not
justify broadening windows after inspection. No model selection,
refitting, causal attribution or promotion from these comparisons.

### 138 result — VERIFIED attribution, transfer UNPROVEN

Protocol efff2da. All fixtures had three scopes and a league.
60 of the 380 older games opened at least 84 hours ahead. They
remain in the raw contrast. Earlier graded counts at 18–36, 36–60,
60–84 hours were 28, 214, 78. V2 had 33, 118, 36 matches at
1–6, 18–36, 36–60 hours with 15, 113, 33 graded respectively.

| Balance | Shared cells before / after grades | Graded fixtures old / V2 | Sum of minima | Effective old / V2 | Gain vs price old / V2 | Gain vs intercept old / V2 |
|---|---:|---:|---:|---:|---|---|
| League | 5 / 5 | 320 / 161 | 161 | 313.06 / 161.00 | .015285 / .001217 | .003265 / -.000096 |
| Hours | 2 / 2 | 242 / 146 | 61 | 112.46 / 93.17 | .012340 / .001566 | .002879 / -.000119 |
| Both | 9 / 9 | 242 / 136 | 61 | 107.53 / 87.50 | .009861 / .001264 | .002661 / -.000165 |

Old minus V2 Brier gain versus price was .013339 before adjustment.
Joint restriction accounts arithmetically for .000696 and changing
weights for .004046. The remaining .008597 (64.4%) is within cells.
Against the intercept the decomposition is .002894 = .000223
− .000155 + .002826. This contrast is descriptive. It cannot
demonstrate an edge, isolate a cause or support time-based rules.

## 137 — Opening shot probability versus break-even, 2026-12-23

Before diagnosis. Keep all 136 and 134 full-match totalShots
forecasts fixed. Unlike 116, 117 and 122, decompose probability
improvement into average adjustment and within-sample variation.
On the older 136 first balanced prices and the 134 first balanced
eligible prices by fixture and scope (include pre-warmup anchors
when finding first), report eligibility, missing outcomes, league
coverage and hours to kickoff. Report the full 134 sample separately.
Require matching reference keys, strict history release and unchanged
prices. Do not select or refit. Use league metadata for coverage only.

On graded rows average within fixture then across fixtures. Let
d be forecast minus one-sided reciprocal price p and r = outcome
minus p. Decompose Brier gain as 2 E[d] E[r] - E[d]^2 plus
2 Cov(d,r) - Var(d). Check this identity for direct, intercept-only
and blended estimates. Measure min, max and weighted mean gap, and
whether any observed blended probability exceeds break-even including
ungraded prices. Separate a revised weight on the archive signal
from the implied intercept in logit space. No under price inferred.
The average difference between outcome and reciprocal price does
not identify bookmaker margin. No qualification from this diagnostic.

### 137 result — VERIFIED attribution, advantage UNPROVEN

Protocol 0f0e991. Forecast probabilities and choices unchanged.
134 had 795 supported openings, including 234 without forecasts
at that time. Keep those out rather than substitute later prices.
League counts include pending fixtures. Both periods cover Serie A,
La Liga, Premier League, Bundesliga and Ligue 1. Counts in that
order were 105/93/68/72/42 earlier, 55/39/37/31/25 at V2 opening.
Hours, reciprocal price, observed overs and gap use graded matches.

| Sample | Rows / graded / graded fixtures | Mean hours | Reciprocal / observed % | Blend minus price pp (mean, min, max) | Positive rows / matches including pending |
|---|---|---:|---|---|---|
| 136 | 1140 / 1140 / 380 | 68.19 | 50.49 / 38.68 | -8.50, -21.54, -0.90 | 0 / 0 |
| 134 first | 561 / 483 / 161 | 35.05 | 50.91 / 44.72 | -1.17, -2.93, +0.12 | 1 / 1 |
| 134 all | 969 / 810 / 165 | 26.21 | 50.94 / 45.22 | -1.19, -2.93, +0.33 | 4 / 2 |

| Sample | Direct Brier gain level / variation | Control level / variation | Blend level / variation | Logit intercept / archive contribution |
|---|---|---|---|---|
| 136 | .013924 / .001030 | .012005 / -.000247 | .012840 / .001716 | -.23292 / -.11224 |
| 134 first | .002742 / -.017459 | .001225 / .000089 | .001310 / -.000093 | -.04032 / -.00662 |
| 134 all | .001784 / -.015605 | .001141 / -.000018 | .001218 / -.000168 | -.04109 / -.00655 |

The average shift accounts for 88.2% of the earlier blended gain.
The adjustment went below break-even for every earlier forecast,
including the best. Variable adjustments lost accuracy on later
openings. The two samples also differ in lead times. The analysis
does not identify a causal effect of timing or the actual margin.

## 136 — Earlier season challenge for direct distributions, 2026-12-23

Before outcome evaluation. Does the small contribution of 134
persist in a separate period with fewer repeated quotes? Use 113
time separation, all five 119 markets, verified 089 counts and
first balanced 099 prices per fixture and scope. No V2 fixture in
the archive. Reset all fitted parameters. Train each distribution
only on earlier matches with kickoff plus three hours strictly
before November 1, 2025 UTC. Treat release as kickoff plus three
hours throughout this historical challenge only. Later prior games
may update profiles and calibration strictly before the UTC quote
day. Keep historical closing prices out of prediction and selection.

Use the 134 design, shrinkage, warm-up, direct and matched Brier
comparisons, corrected paired intervals over five markets, minimum
150 matches, minimum 100 first positive choices and positive lower
95% ROI limit. No V6 or official closes in V1. Report exact later
099 closing proxies separately. This can only falsify portability.
It cannot validate the inspected earlier season as prospective.

### 136 result — REJECTED

Protocol b42c0e6. 4,185 fixtures before the split, 3,491 training
fixtures, 1,643 later profile fixtures. All 11,675 opening prices
supported, 10,866 after warm-up. No V2 prices or outcomes used.

| Target | Matches | Brier direct / blend / control / price | Adjusted paired interval | Picks | ROI % [95%] | Historical pairs CLV % |
|---|---:|---|---|---:|---|---|
| Shots | 380 | .234972 / .235370 / .238168 / .249926 | -.005041 to -.000635 | 0 | – | – |
| On goal | 788 | .249458 / .244050 / .244172 / .248451 | -.000812 to .000583 | 0 | – | – |
| Corners | 882 | .253775 / .248550 / .248514 / .248547 | -.000552 to .000610 | 20 | -5.05 [-44.50, 35.70] | 1 +7.14 |
| First half | 788 | .249458 / .245076 / .244989 / .245790 | -.000143 to .000328 | 468 | -1.21 [-10.87, 8.14] | 30 +0.30 |
| Second half | 788 | .253718 / .247206 / .247159 / .247432 | -.000043 to .000139 | 0 | – | – |

Shots improved on the control but did not clear the one-sided
break-even price for any choice. No official CLV or forward claim.

## 135 — Cross-stat dependence at simultaneous thresholds, 2026-12-23

Before outcome evaluation. The 134 direct models can be stale.
Test if deviations from the other two simultaneously quoted
statistics help correct them. For each of the three regulation
targets use the two other markets as marginal constraints. Exclude
the target price entirely from this projection. 088 used historical
shot accuracy, 081 compared team and total prices within a statistic.
One-sided over probabilities include unknown margin and unconditional
dependence may not persist within teams.

Use 129 verified receipts with 134 supported direct distributions
and 091 labels. Require three distinct unambiguous statistics on
the same fixture, teams, kickoff, scope and receipt, all decided
more than 15 minutes before kickoff. Use latest creation for the
decision. Require the total shot line above the on-target line.
No reliance on results for linkage or selection.

For each exact triple of half-lines, form an eight-cell table of
over/under indicators on all 5,828 earlier fixtures in that scope,
adding half an observation per cell. Use iterative proportional
fitting to match all three 134 direct probabilities. Then constrain
only the two companion marginals to their prices as defined in 081,
starting at the fitted table. The remaining marginal is the revised
direct prediction. Require marginal errors below 1e-10.

Use identical 134 daily blend and first choice on both projections
with the unmodified direct blend as control. Keep the 134 price-only
intercept comparison separately. Require better Brier than both,
price and V6, 150 graded fixtures, adjusted paired upper limit
below zero vs the unmodified blend across three tests, 100 graded
first choices with positive lower 95% return. Report later exact
closes including unresolved decisions. Historical rejection only,
no selection on probabilities from inspected outcomes.

### 135 result — REJECTED

Protocol 0f9d55e. 6,585 aligned prices, 6,216 linked to 134.
1,422 complete triples over 264 matches, 957 forecasts per target
after warm-up, 807 graded on 164 matches. Each local projection
was independently verified by a simultaneous Newton solution.

| Target | Brier joint / direct blend / price with intercept / price / V6 | Paired interval | Graded picks | ROI % [95%] | Exact closes/all picks |
|---|---|---|---:|---|---|
| Shots | .250362 / .250436 / .250357 / .251471 / .271212 | -.000289 to .000137 | 7 | 9.86 [-71.86, 67.00] | 0/8 |
| On goal | .249041 / .249027 / .249021 / .247936 / .250499 | -.000015 to .000042 | 164 | 0.13 [-16.65, 16.78] | 19/190 (+3.05%) |
| Corners | .247609 / .247731 / .247705 / .247138 / .252673 | -.000360 to .000110 | 0 | – | – |

No graded choices had exact closes. None beat all comparisons.
The 099 archive has 258 triples of earliest balanced prices, at
most 86 distinct matches before warm-up. It cannot provide 150
historical test fixtures for this protocol.

## 134 — Conditional distribution learned from complete counts, 2026-12-23

Before outcome evaluation. Can complete prior distributions contribute
information beyond a conservative recalibration of the current price?
Unlike 112, learn the entire probability mass directly, independently
for team at home, team away and the sum. No Poisson assumption or
aggregation of independent team predictions. 119 used the smaller
archive of quoted lines as its training observations. Here use all
eligible fixtures from 089 with the three target statistics in the
relevant period, even without odds. The key risk is that prior counts
add no useful information to today's market and magnify stale form.

Preflight found 5,828 complete 089 fixtures per period. All V2 half
lines are inside the observed range at the upper end. Use 092 history
rules for both teams' production and allowance in the relevant period,
ten games, minimum five, 90-day half-life, 12 features. Use prior
kickoff plus three hours only inside the older archive. Freeze fitting
before V2 at the July 1 release floor. For V2 update profiles from 091
verified releases strictly before the UTC quote day. Keep supported
quotes from the corrected 119 universe including ungraded decisions.

Fit the count probabilities by penalized multinomial likelihood.
Each integer k from zero to the training maximum plus one has a
baseline log weight, with half a pseudo-observation per category
at the mean profile. Tilt by two linear predictors on standardized
profile features clipped at three standard deviations. Multiply
the first by z = 2 sqrt(k+.375) minus its training mean, the second
by min(z²,9). Fixed ridge precisions 100 and 400 respectively.
Sum probabilities above each line. Measure local logit scale using
the full penalized Hessian and tail gradient. Compare with 133
on the same original choices where supported. This comparison
excludes profile uncertainty and the fits have different targets.
It cannot establish a calibrated confidence interval.

After 50 released V2 matches per market fit a daily offset logistic
regression, one unit per fixture across eligible rows. Control is
the market logit plus an intercept with ridge precision 25. Add a
weight in [0,1] with precision 16 on archive minus market logit.
Use unchanged 131 decision, evidence and five-test historical gates.
Report direct archive Brier as a diagnostic alongside the blended
forecast and all references. No new prospective rule or selection
on local scale. Never change historical choices or 097.

### 134 result — REJECTED

Protocol faa178b. 5,112 of 5,828 earlier matches had sufficient
histories. All 15 distributions fitted. V2 profiles could update
from 567 verified fixtures. Day-median archive weight and ROI
are percent. The last column compares local parameter scales on
matched 133 choices before the V2 blend warm-up requirement.

| Target | Supported / forecast / graded / matches | Brier direct / blended / control / price / V6 | Adjusted paired interval | Archive weight | Graded picks | ROI [95%] | Smaller/paired, median direct / 133 |
|---|---|---|---|---:|---:|---|---|
| totalShots_ALL | 1451 / 969 / 810 / 165 | 0.265240 / 0.250368 / 0.250295 / 0.251418 / 0.270934 | -0.000320 to 0.000472 | 1.22 | 2 | -100.00 [-100.00, -100.00] | 62/62 0.108711 / 0.320545 |
| shotsOnGoal_ALL | 2411 / 1832 / 1614 / 221 | 0.257574 / 0.250054 / 0.250136 / 0.248656 / 0.252884 | -0.000707 to 0.000542 | 4.68 | 221 | -0.68 [-14.76, 13.14] | 159/160 0.100290 / 0.220526 |
| cornerKicks_ALL | 2438 / 1858 / 1637 / 221 | 0.251734 / 0.247186 / 0.247153 / 0.247245 / 0.251759 | -0.000097 to 0.000165 | 0.91 | 0 | – | 181/181 0.091906 / 0.153464 |
| cornerKicks_1ST | 2433 / 1854 / 1633 / 221 | 0.256424 / 0.248199 / 0.248130 / 0.247745 / 0.250295 | -0.000042 to 0.000183 | 0.06 | 0 | – | 69/69 0.095047 / 0.232766 |
| cornerKicks_2ND | 2227 / 1647 / 1469 / 210 | 0.247568 / 0.245091 / 0.245055 / 0.245372 / 0.249006 | -0.000062 to 0.000136 | 0.32 | 11 | -61.64 [-100.00, -4.18] | 189/190 0.089749 / 0.202190 |

Zero of 234 graded picks had a later official comparison. Across
all actions, shots had 0/2, on target 20/255 (+2.54% mean), second
half 0/12. No full or first-half corner picks. The two total-shot
losses give a degenerate empirical interval with no precision.
The direct distribution had smaller local parameter scale in
660/662 comparisons yet worse Brier than price in all five tests.
The blend beat price for shots, full and second-half corners,
but the control did better on each. Only shots on goal improved
over control, by .000081 and without beating price. No retention.

## 133 — Parameter uncertainty on the original decisions, 2026-12-23

Before diagnosis. How many nominally positive 132 V2 actions
withstand plausible coefficient error? Keep all five original
candidate forecasts, the first choices and all outcomes unchanged.
Rebuild the exact daily design on released fixtures. Check equality
with original forecasts before measuring curvature. Invert the
unit-ridge logistic Hessian with equal fixture weight. For each
original choice, estimate logit spread sqrt(x' H^-1 x) and subtract
1.644854 spreads from the chosen side's logit. Count original
choices still positive at that probability, including pending
actions. Compare to the original graded and exact closing counts.
No second choice, outcome optimization, parameter search or new ROI.
This is a fixed local sensitivity check. Repeated prices and model
misspecification make the approximation unsuitable for promotion.
If fewer than 100 graded first choices remain in any market, even
the minimum historical size is unavailable there. 132 remains rejected.

### 133 result — VERIFIED sensitivity, advantage UNPROVEN

Protocol c7dce24. Original forecasts on all 11,617 prices matched
within 1.12e-16, with identical first choices and training cutoffs.

| Target | Choices | Graded | Exact closes | Both | Median logit scale | Still positive |
|---|---:|---:|---:|---:|---:|---:|
| Shots | 69 | 51 | 14 | 0 | .32353 | 0 |
| Shots on goal | 170 | 144 | 18 | 0 | .22270 | 0 |
| Corners | 197 | 180 | 5 | 0 | .15737 | 0 |
| First half | 80 | 65 | 13 | 1 | .25942 | 0 |
| Second half | 207 | 181 | 18 | 1 | .20559 | 0 |

An independent break-even logit calculation found a maximum distance
of 1.199952 local scales on 298 overs and 1.305440 on 425 unders.
Neither reached the fixed 1.644854 perturbation. No choice is robust
to this stress. This does not establish that each true EV was negative.

## 132 — Match earlier opposition and venue, 2026-12-23

Before outcome evaluation. Absolute volume conflates team strength
and fixture difficulty. Do the two teams' earlier counts against the
same opponents in the same venue role help beyond ordinary form?
080 estimated global ratings. 112 used covariances of counts. This
test matches the two schedules directly. Common opponents need not
be representative and may have changed strength between meetings.

Use the 130 protocol and gates for both periods, all five markets,
including corrected quote scope and later closes. Replace residual
features by prior count profiles from 089 and 091 including verified
half counts. For each participating team use the latest released
match per opponent and venue role before the UTC quote day, omitting
direct meetings. Use all opponents with 180-day kickoff half-life.
For home prices average the home team's production and away team's
allowance. Reverse for away, sum the two for totals. Control for this
estimate minus line divided by sqrt(line) plus 130 price and venue
covariates. Zero gap when either history is empty.

Recompute both profiles on just the common (opponent, role) pairs
with the smaller weight for each pair on both sides. Add one feature,
the resulting change from unrestricted volume divided by sqrt(line),
multiplied by common weight / (common weight + 5). Zero with no
overlap. Report support and both historical periods, without selecting
on overlap. Same 50 prior fixture minimum and decision rule as 130.
No prospective claim or change to frozen rules.

### 132 result — REJECTED

Protocol 3b98ede. Same releases and historical limitations as 130.
Overlap counts prices with at least one matched opponent and role,
including ungraded prices. ROI and CLV are percent. Pairs are older
proxies or exact V2 closing comparisons on graded picks. The last
column includes pending and unconfirmed picks.

| Market period | Overlap | Graded matches | Brier model / control / price / V6 | Adjusted paired interval | Graded picks | ROI [95%] | Pairs CLV | All closes/picks CLV |
|---|---:|---:|---|---|---:|---|---|---|
| totalShots_ALL earlier | 1140/1140 | 380 | 0.243001 / 0.243155 / 0.249926 / – | -0.001436 to 0.001122 | 32 | -16.09 [-49.84, 18.91] | 12 0.66 | – |
| totalShots_ALL v2 | 1508/1532 | 252 | 0.253277 / 0.253124 / 0.250547 / 0.275870 | -0.002054 to 0.002339 | 51 | -4.04 [-31.24, 22.94] | 0 – | 14/69 0.24 |
| shotsOnGoal_ALL earlier | 2364/2364 | 788 | 0.245920 / 0.245567 / 0.248451 / – | -0.000449 to 0.001140 | 57 | -27.37 [-51.77, -1.58] | 19 -2.99 | – |
| shotsOnGoal_ALL v2 | 2516/2555 | 302 | 0.251056 / 0.251752 / 0.248620 / 0.253125 | -0.002170 to 0.000751 | 144 | -2.19 [-19.60, 14.95] | 0 – | 18/170 -0.35 |
| cornerKicks_ALL earlier | 2634/2634 | 882 | 0.254238 / 0.254008 / 0.248547 / – | -0.000351 to 0.000803 | 668 | -3.11 [-10.43, 4.02] | 100 2.50 | – |
| cornerKicks_ALL v2 | 2543/2582 | 302 | 0.249328 / 0.249305 / 0.248288 / 0.252249 | -0.000349 to 0.000384 | 180 | -4.76 [-18.93, 8.86] | 0 – | 5/197 0.43 |
| cornerKicks_1ST earlier | 2364/2364 | 788 | 0.251712 / 0.251263 / 0.245790 / – | -0.000855 to 0.001806 | 758 | -6.03 [-12.84, 0.82] | 101 0.59 | – |
| cornerKicks_1ST v2 | 2538/2577 | 302 | 0.248668 / 0.248391 / 0.247058 / 0.249858 | -0.000122 to 0.000682 | 65 | -19.74 [-41.97, 2.88] | 1 1.52 | 13/80 0.43 |
| cornerKicks_2ND earlier | 2364/2364 | 788 | 0.249080 / 0.248929 / 0.247432 / – | -0.000357 to 0.000661 | 317 | -12.21 [-22.58, -1.93] | 84 1.55 | – |
| cornerKicks_2ND v2 | 2332/2371 | 291 | 0.245313 / 0.245189 / 0.245718 / 0.248535 | -0.000379 to 0.000660 | 181 | 2.06 [-12.57, 16.69] | 1 0.46 | 18/207 0.59 |

The only positive return, second-half corners in V2, was negative
in the earlier period. In V2 the control also beat price on this
market and improved slightly on the matched model. None qualified.

## 131 — Rapid repeat attempts conditional on volume, 2026-12-23

Before outcome evaluation. Does an attack that often produces a
second shot within ten seconds meet a defence prone to conceding
such sequences? 086 measured score states, 098 shot quality. A
rapid pair need not be a rebound or even the same possession.
Conditional on n shots in a half, subtract the expected number
of close unordered pairs under independent uniform integer clocks
on 0..2699 seconds. Count ties with distinct IDs. Exclude added
time from this calculation and volume, never pair across halves.
Use regulation time for full markets and the corresponding half for
each corner half. Require unique attempt IDs, valid clocks, team
and full totals including added time, consistent copies and the
same time and identity guarantees as 095 with 089 and 091 counts.

Use the latest ten eligible prior fixtures per team (minimum five),
90-day half-life, released strictly before the UTC quote day. Divide
weighted excess pairs by weighted shots plus ten. Average attacking
and opponent conceding rates and take their product as a second
feature. Average those two features separately across both attacks
for totals. Control for historical shot volume (average attack and
allowance, sum sides for totals), home and total flags, log price
odds, log line and log hours to kickoff. Fit daily 083 price-offset
logistic models with unit ridge and equal fixture weight after 50
released training matches. Evaluate five separate 119 markets using
corrected 125 scope and closes, more than 15 minutes before kickoff.
Keep ungraded picks for closing coverage. Require 150 graded matches,
better Brier than price, V6 and control, adjusted paired upper limit
below zero for five comparisons and 100 graded first positive picks
with positive lower 95% ROI limit. Historical screen only.

### 131 result — REJECTED

Protocol 5df3765. Pinned decompressed clock digest
`20138a0905ba7c836ae8e76fbc4a2bc92e79cae1bcb348571e92c084d6a8223d`.
9,678 older copies and 527 recent maps. 3,309 accepted, 2,804 missing,
281 with incomplete totals and one invalid clock. Historical release
has the same file time and savedAt limitations as 095.

| Target | Predicted / graded / matches | Brier model / control / price / V6 | Adjusted paired interval | Picks graded | ROI % [95%] | All closes/picks CLV % |
|---|---:|---|---|---:|---|---|
| totalShots_ALL | 969 / 810 / 165 | 0.252161 / 0.251932 / 0.251418 / 0.270934 | -0.004717 to 0.005261 | 115 | -15.66 [-32.92, 2.33] | 16/137 3.02 |
| shotsOnGoal_ALL | 1826 / 1608 / 220 | 0.253336 / 0.252182 / 0.248506 / 0.252964 | -0.003095 to 0.005362 | 215 | 1.80 [-12.09, 15.57] | 16/244 1.16 |
| cornerKicks_ALL | 1852 / 1631 / 220 | 0.248786 / 0.248643 / 0.247203 / 0.251902 | -0.002264 to 0.002505 | 197 | -9.73 [-23.62, 3.76] | 15/225 -0.49 |
| cornerKicks_1ST | 1848 / 1627 / 220 | 0.248938 / 0.250024 / 0.247832 / 0.250326 | -0.006990 to 0.004699 | 143 | -3.58 [-19.29, 12.04] | 10/163 -0.35 |
| cornerKicks_2ND | 1641 / 1463 / 209 | 0.248247 / 0.247028 / 0.245200 / 0.248919 | -0.003187 to 0.005584 | 189 | 0.77 [-11.99, 13.69] | 19/217 0.07 |

Zero of 859 graded choices had linked official closes. All 76
exact pairs were among the ungraded choices. The two positive
historical returns include losses in their intervals and neither
beat price or control on probability accuracy. No retained model.

## 130 — Team variation conditional on the quoted volume, 2026-12-23

Before outcome evaluation. Does excess variation around earlier
bookmaker-implied counts add information to an estimate of team
bias? 112 used unconditional team moments around their own means.
104 used repeated team errors in binary outcomes. Here estimate the
second Poisson residual at the actual earlier price and use its
interaction with the position of today's line. A persistent miss
in the implied mean could mimic excess variance. The one-sided
break-even proxy makes this particularly plausible for shots.

Use the 119 decision universe with both source corrections. Fit
independently for each of five markets. Use first balanced 099
prices per match and scope with 089 counts for the historical
period. Inside that period only, proxy release by kickoff plus three
hours. Seed V2 with that history at the July 1 release floor. For
V2 use exact verified 091 released counts, including half checks.
Do not use the target fixture's result before any of its prices.

Map the half-line and probability to the Poisson rate m as in 081.
At each UTC quote day, for past fixtures with available grades,
use only their first balanced price in each scope. For observed
count x accumulate (x-m)/sqrt(m) and ((x-m)^2-x)/m. For team lines
maintain separate attacking and conceding histories, then average
the two relevant profiles. For totals maintain direct total errors
for both teams and average their profiles. Use a 180-day kickoff
half-life and ten unit-weight zero residuals as prior per profile.

Compare daily price-offset logistic models with 083 design and
unit ridge. Control uses intercept, home and total indicators,
logit price, log line, log lead hours and first residual. Add the
second residual and its product with logit price. Weight each
fixture once across calibration rows. Require 50 earlier released
training matches. Retain all V2 quotes more than 15 minutes before
kickoff including ungraded decisions. Apply 119 historical screen
in each period, except no V6 on older prices, with five comparisons
and first positive action per market and match. Report exact later
V2 closes. No tuning or new prospective model. Both periods have
been inspected previously and cannot qualify a model independently.

REJECTED. Run with `python -u scripts/offline_v2/run_conditional_dispersion.py`.
10,866 older and 11,617 V2 prices. V2 identity, price, outcome,
release, quote time and V6 checked against the corrected 119 replay.
Paired intervals compare candidate minus control Brier. ROI and CLV
are percent. The older pairs are historical proxies. Only V2 uses
official later closes. The final column includes ungraded decisions.

| Market period | Matches | Brier candidate / control / price / V6 | Adjusted paired interval | Graded picks | ROI [95%] | Pairs CLV | All closes/picks CLV |
|---|---:|---|---|---:|---|---|---|
| totalShots_ALL earlier | 380 | 0.244779 / 0.241937 / 0.249926 / – | -0.001809 to 0.007666 | 64 | -18.03 [-42.28, 6.33] | 20 2.74 | – |
| totalShots_ALL v2 | 252 | 0.254361 / 0.253459 / 0.250547 / 0.275870 | -0.001716 to 0.003569 | 39 | -27.33 [-58.15, 3.97] | 0 – | 18/58 0.82 |
| shotsOnGoal_ALL earlier | 788 | 0.250828 / 0.246194 / 0.248451 / – | 0.000798 to 0.008875 | 145 | -16.09 [-33.82, 1.65] | 43 -2.25 | – |
| shotsOnGoal_ALL v2 | 302 | 0.253208 / 0.252536 / 0.248620 / 0.253125 | -0.000020 to 0.001377 | 88 | -6.89 [-28.98, 15.87] | 0 – | 20/112 0.46 |
| cornerKicks_ALL earlier | 882 | 0.258556 / 0.256166 / 0.248547 / – | 0.000667 to 0.004212 | 683 | -12.35 [-19.42, -5.18] | 101 1.60 | – |
| cornerKicks_ALL v2 | 302 | 0.249022 / 0.249133 / 0.248288 / 0.252249 | -0.001306 to 0.001026 | 201 | -11.41 [-24.94, 2.51] | 2 -0.48 | 5/218 -0.57 |
| cornerKicks_1ST earlier | 788 | 0.256868 / 0.255408 / 0.245790 / – | -0.000331 to 0.003279 | 749 | -4.54 [-11.37, 2.27] | 102 0.78 | – |
| cornerKicks_1ST v2 | 302 | 0.248511 / 0.248428 / 0.247058 / 0.249858 | -0.000458 to 0.000657 | 96 | -4.64 [-22.86, 13.44] | 1 -0.99 | 17/114 0.38 |
| cornerKicks_2ND earlier | 788 | 0.249440 / 0.249184 / 0.247432 / – | -0.002021 to 0.002653 | 519 | -10.82 [-18.79, -2.71] | 98 1.23 | – |
| cornerKicks_2ND v2 | 291 | 0.246269 / 0.245576 / 0.245718 / 0.248535 | -0.000745 to 0.002068 | 185 | -9.99 [-23.83, 4.03] | 0 – | 17/210 -0.38 |

All ten ROI estimates were negative. The older on-target and full
corner models were significantly worse than their controls. No V2
candidate beat the price. Three graded V2 decisions have official
closes. The other 74 of 77 pairs are outside the graded sample.

## 129 — Source update timing and simultaneous prices, 2026-12-23

Before outcome analysis. The 102 and 083 projections yield 897
verified receipts. Five extra anchors duplicate a team scope on
another line. Exclude ambiguous triples entirely. Exclude all
known bad snapshots and unverified receipts before forming triples.
Use original 081 full-time shots, shots on goal and corner anchors,
same kickoff, hash and event. Require the exact quoted side, line,
scope and price on open prematch 102 outcomes. Use the latest
changedDate for either quoted side as that line's update time.
Do not treat this as proof of the time the price was executable.

Preliminary coverage before limiting decision time. 541, 872 and
887 triples. A spread above a minute in 105, 157 and 143 respectively.
Test whether relative age changes how much trust to put in the
081 implied count discrepancy. Price-only data available no later
than the last score in each triple. Require more than 15 minutes
before kickoff. Control uses 083 daily price-offset logistic ridge
with intercept, home and total indicators, price logit, log lead
hours and 081 gap. Add log(1 + minutes since the latest change
on this line), log(1 + minutes behind the newest of the three)
and the product of the latter with gap. No lag threshold or
filter by movement. Per statistic require 50 earlier released
091 verified games before the quote day. Match weight one.
Use 081 choice rule, three-test adjustment and all screening
criteria including comparison to V6, price and control. Report
exact later closing comparisons independently. Do not select
or promote using this previously inspected sample.

### 129 result — REJECTED

Protocol e674d28. After timing checks, 506 shot, 838 on-target
and 851 corner triples, covering 281, 335 and 335 fixtures. The
decision clock used the last score in each triple. After warm-up
and before checking grades there were 1,077, 1,905 and 1,938 rows.

| Target | Graded / fixtures | Brier timing / control / quote / V6 | Adjusted timing minus control | ROI [95%] / graded picks | Official before grading / all picks |
|---|---:|---|---|---|---|
| Shots | 915 / 191 | .255336 / .252218 / .251235 / .276138 | [-.001617,.007906] | -11.85% [-29.08%,+5.02%] / 128 | 17/151, +1.85% |
| On goal | 1,701 / 234 | .252069 / .251249 / .248925 / .253453 | [-.002303,.003965] | +6.56% [-7.07%,+20.44%] / 227 | 16/255, -0.25% |
| Corners | 1,725 / 234 | .251292 / .249051 / .247309 / .253065 | [-.001955,.006780] | -14.56% [-27.50%,-1.63%] / 219 | 20/248, +0.86% |

No candidate beat the matched control or price. None of the
574 graded choices had a later official comparison. No promotion.
Exposure to unchanged quotes does not establish stale pricing.

## 128 — Simultaneous corner price constraints, 2026-12-23

Before optimization. Can any coherent distribution of home and
away counts support all simultaneous full-match corner quotes
without positive EV? Test 085 complete two-sided half lines with
083 linkage and all three scopes. Remove source exclusions before
grouping. Require same event, fixture, kickoff, receipt, hash and
decision before kickoff. No outcomes, implied Poisson model,
estimated margin removal, interpolation or later prices.

For each receipt maximize the minimum gross return over all pairs
of nonnegative integer counts with unit virtual allocation across
quoted sides. Saturate each team's grid at the first integer above
the largest team or total line. Verify the dual distribution over
states is nonnegative, unit mass and attains the same bound to
1e-7. Compare with the largest single-line guaranteed return
1/(1/over+1/under). Require a bound above one by more than 1e-7
before investigating any apparent inconsistency and verify it at
source. This is a feasibility diagnostic. Simultaneous execution
and fresh prices are unproven. No betting, scoring or promotion.

### 128 result — VERIFIED consistency within tested sets

Protocol 58e427f. Used 085 ladder digest 426fd085…9477bf5 and
the 083 receipt linkage. Nine incomplete sets skipped. Checked
16,713 lines across 888 receipts on 342 fixtures. All 888 dual
distributions certified the bounds within 4.12e-14. No bound
exceeded one, or improved on the best single-line floor by
more than 8e-15. The median floor was .922306 and maximum .924375
gross per virtual unit. The quoted home, away and combined lines
were compatible with a common distribution at each receipt.
This does not test predictive accuracy, trade execution, price
changes between receipts, half-time markets or actual returns.

## 127 — Learn how much to trust each forecast over time, 2026-12-23

Before evaluation. Does an adaptive combination of quote, 120-day
history and long history outperform a fixed combination in both
periods? The main risk is chasing noise in a handful of recent
games. Use 121 historical predictions and corrected 125 inputs for
the two changed V2 markets, original 120 for the three unaffected.
Keep the original quote candidates, features, time restrictions and
grade handling. Use all five markets separately, no parameter grid.

Start each period independently with equal weights. At each UTC
decision day use every earlier fully released match in that market.
For each of three forecasts take mean binary log likelihood across
its prices per fixture. Sum across fixtures with exponential decay
from their release times, 45-day half life as in 079. Normalize the
three exponentials to unit sum. Use the resulting weighted mean
probability for all quotes that day. Compare with the fixed equal
mixture on identical prices. Never use any pending label.

Require the 119 screen on V2 and separately on 121 with the same
thresholds except V6 absent on older prices. Also require lower
fixture Brier than each constituent. Apply the five-test paired
adjustment in each period. Keep first positive choice per fixture,
and report official V2 closure separately. Earlier availability
remains a proxy. No claim of independent evidence, promotion or
modification of any production policy.

### 127 result — REJECTED

Protocol e3a7d16. Independent DuckDB reconstruction matched all
10,866 older and 11,617 V2 probabilities to 6e-14 and reproduced
every graded choice count and return. Lower Brier is better.

| Target | Period | Fixtures | Brier adaptive / fixed / price | Adjusted difference | ROI [95%] | Graded choices | Official pairs |
|---|---|---:|---|---|---|---:|---:|
| Shots | Earlier | 380 | .241244 / .240590 / .249926 | [-.002973,.004087] | -14.31% [-50.72%,22.55%] | 29 | — |
| Shots | V2 | 252 | .254241 / .253952 / .250547 | [-.003353,.003748] | -2.44% [-20.00%,16.04%] | 111 | 2 |
| On goal | Earlier | 788 | .248775 / .247798 / .248451 | [-.001390,.003494] | -31.36% [-52.96%,-8.86%] | 74 | — |
| On goal | V2 | 302 | .249024 / .249076 / .248620 | [-.000418,.000312] | +15.57% [0.74%,30.34%] | 196 | 2 |
| Corners | Earlier | 882 | .249468 / .250404 / .248547 | [-.002725,.000882] | +2.36% [-17.63%,22.82%] | 87 | — |
| Corners | V2 | 302 | .250709 / .250801 / .248288 | [-.001233,.001045] | -41.26% [-67.95%,-13.95%] | 43 | 2 |
| First half | Earlier | 788 | .249432 / .250253 / .245790 | [-.003936,.002282] | -42.10% [-63.64%,-20.26%] | 61 | — |
| First half | V2 | 302 | .247506 / .247592 / .247058 | [-.000362,.000191] | -8.27% [-37.47%,20.37%] | 41 | 2 |
| Second half | Earlier | 788 | .248167 / .248490 / .247432 | [-.000801,.000145] | -16.64% [-38.80%,5.64%] | 74 | — |
| Second half | V2 | 291 | .247281 / .247217 / .245718 | [-.000831,.000972] | -19.37% [-48.61%,11.21%] | 43 | 2 |

All adjusted intervals contained zero. V2 price Brier was lower
in all five. Ten official pairs among 434 graded V2 decisions.
The historical return sign for on-target selections changed across
periods. No model retained.

## 126 — Why the prospective shot forecasts differ, 2026-12-23

Diagnostic after viewing the first paired prices, before any grades.
Use only 16363733 T_MINUS_3D. Verify original fingerprints, labels,
timing and exact recorded probabilities for the 079 and 097 fits and
paired reference. Isolate time drift from membership. Decompose
the logit gap into the four existing terms. Reproduce the training
digest for both nested fits. Attribute the paired change to each
excluded receipt category using the exact average marginal logit
change over every group removal order. Keep the original penalty,
cutoff and within-match weights, with no row reweighting. Reconcile
the endpoint coefficients and logit gaps. Count lost total-shot
training rows by cause. No new choices, scoring of old fixtures,
outcome checks, forecast writes or model changes.

### 126 result — VERIFIED attribution, value UNPROVEN

Protocol 77e40bf. Both paired digests, controls and endpoint
coefficients reproduced from 130 raw receipts per source. 1,130
rows from 149 fixtures became 921 from 123. Six inconsistent half
sums removed 42 rows, 19 missing receipts removed 155, and one
unconfirmed result removed 12. All 1,002 totalShots V6 rows in
this cutoff are accounted for. 291 outside domain, 693 missing
the role history and 18 verified. [096](#096--venue-role-and-attack-versus-allowance-2026-12-21)
already tested rebuilding history with a different release rule.
That failed the historical screen. Do not repair frozen scores.

Effect on log odds from actual 079 to 097 for 16363733. Averaged
over six orders using eight distinct subset fits. Positive means
removing the group increased the probability. Drift compares the
newer 079 to the original reference at the paired cutoff.

| Scope | Time drift | Missing receipt | Half sums | Unconfirmed | Net |
|---|---:|---:|---:|---:|---:|
| Home | +.000028 | -.165033 | +.038653 | +.011380 | -.114971 |
| Away | +.000043 | -.157206 | +.024233 | +.009419 | -.123511 |
| Total | +.000044 | -.169712 | +.039691 | +.011768 | -.118209 |

The shared intercept and type effects were -.086531 and -.026747.
For total, the residual and role features added -.000141 and
-.004833. The three recorded probability gaps are dominated by
the receipt filter, especially the 19 missing matches. No evidence
yet on which estimate is closer to the truth.

## 125 — Effect of correcting the training prices, 2026-12-22

Before refitting. On the two affected markets only, exclude all
verified bad keys before daily calibration, selection and closing
comparison. Replay both 120 and 123 unchanged, including the same
archive, fixed features, verified release dates, five-way adjustment,
and 119 screen. Check retained decision keys, prices and grades
against 120. Recompute the first eligible action and quantify changes
against the frozen choices after direct exclusions. No new features,
parameters or promotion. Historical V6 inputs and older archive data
remain as originally captured. Only the V2 scope and interval errors
are addressed. Do not reinterpret a successful replay as an
independent evaluation.

### 125 result — REJECTED, 2026-12-23

Protocol bc2a950, runner 4f44f6d. On target 2,555 prices and
2,310 grades, corners 2,582 and 2,334. Each has 302 graded fixtures.
Retained prices, labels, release dates, decision times and V6
probabilities matched. The first-quote model uses 120 as control.
Choices show shared / dropped / new versus direct exclusions.

| Target and study | Brier model / price / control / V6 | Adjusted difference vs control | Choices | ROI [95%] | Exact closes / graded |
|---|---|---|---|---|---|
| On goal 120 | .249948 / .248620 / .249934 / .253125 | [-.002773,.002745] | 184/3/6 | +21.84% [+4.98%,+37.77%] | 0/162 |
| On goal 123 | .249975 / .248620 / .249948 / .253125 | [-.000910,.000949] | 210/9/10 | +12.87% [-2.16%,+28.21%] | 0/189 |
| Corners 120 | .251202 / .248288 / .254796 / .252249 | [-.006403,-.000872] | 186/2/2 | -16.74% [-31.11%,-2.28%] | 2/171 |
| Corners 123 | .251006 / .248288 / .251202 / .252249 | [-.000810,.000417] | 156/2/7 | -12.11% [-27.50%,+3.27%] | 2/150 |

No price benchmark beaten. Official pairs before grade filtering
16/190, 19/220, 10/188 and 8/163 in table order. Graded corners
averaged -1.21% CLV in both cases. The recent positive return for
on-target 120 has no joint closing evidence and remains exploratory.

## 2026-12-22 — Source correction following 124

See [team scope evidence](v2-backend-verification-status.md).
Seven additional 120/123 decision prices were wrong. Five full-time
corner and two on-target prices from 16541524 and 16541533. Checked
the exact selection keys against the original predictions in both
experiments. Applied both source exclusions to the original choices
without substituting a later action.

| Study | Market | Retained picks | Graded | Historical ROI | Exact close / graded |
|---|---|---:|---:|---:|---:|
| 120 | Corners | 188 | 171 | -16.77% | 2 |
| 120 | On target | 187 | 160 | +21.93% | 0 |
| 123 | Corners | 158 | 149 | -14.17% | 2 |
| 123 | On target | 219 | 188 | +11.59% | 0 |

No changes to total shots or half corners. 120 now has 68/806
official pairs and 8/704 among graded choices. This supersedes
124 for choice counts. Original fits used contaminated training
history, so subtraction alone does not establish a clean backtest.
Both experiments remain REJECTED. Preserve old reports for audit.

## 124 — Closing coverage and joint evidence, 2026-12-22

Before diagnosis. Partition all 120 prices by where an exact official
closing comparison becomes unavailable. Use pinned 081/082 at their
original cutoff and 091 outcome status. Use both over and any quoted
under as separate directions. Report distinct fixtures and counts
of earlier odds, with no future filtering or return analysis. Keep
unfinished events separate. Check for an official T-10 at the same
kickoff, statistic, period, scope, line, offer and direction strictly
after the decision. Measure coverage conditional on any official
capture and separately for all earlier decisions. Validate the
registered rounded-minute checkpoint policy. Attribute the original
120 picks separately and reconcile against stored coverage and grades.
Cross-check the source snapshots and closing rows read-only in V2.
No score changes, synthetic grades, line interpolation or new gate.

### 124 result — VERIFIED attribution, PARTIAL joint evidence

Protocol b057286. Pinned 120 and 091 before any exclusions. All
choice counts and official comparisons reconciled. The 081/082
sample had 22 fixtures with official captures. 22/22 original
Kambi event payload hashes, kickoff times and receipt times matched.
The 298.481-second historical quote meets the registered rounded
minute policy. The other 21 were between 554 and 599 seconds.

The old mapper assigned minute intervals to ALL. Of 1,427 observed
T-10 offers, 95 belong to intervals. The corrected mapper returned
1,332 identical valid prices and no interval keys or duplicates.
Three of the original 11,627 earlier anchors are also intervals.
All three are ungraded. The table excludes those exact quotes
and their closing equivalents. Both sides count where offered.
Keep original choices and never substitute a subsequent action.

| Target | Fixtures with capture / all | Earlier sides | No capture | Exact / with capture | Graded and exact | Exact / picks | Exact / graded picks |
|---|---:|---:|---:|---:|---:|---:|---:|
| Shots | 21/282 | 1532 | 1400 | 130/132 | 15 | 12/129 | 2/111 |
| On goal | 22/339 | 2557 | 2410 | 147/147 | 21 | 15/188 | 0/161 |
| Corners | 22/339 | 5174 | 4874 | 300/300 | 42 | 10/190 | 2/173 |
| First half | 22/339 | 5154 | 4854 | 300/300 | 42 | 10/76 | 2/65 |
| Second half | 21/322 | 4742 | 4466 | 276/276 | 42 | 21/226 | 2/197 |

1,153/1,155 conditional pairs. Two shot lines unavailable. Only
68/809 actions have a corresponding official quote and just 8/707
graded actions. Conditional coverage cannot satisfy the 80% gate.

**Correction to 120–123.** The 16363721 T-30 interval was one
ungraded action in both 120 and 123. 120 has 27 unresolved of
188, 15 official pairs, average +1.33% CLV before grading. Removing
this row changes the 121 arithmetic limits to +3.77% through +32.87%.
123 has 19 pairs on 220 actions, mean -0.35%. None of these pairs
have verified grades. The graded sample, returns and rejection
stand. Earlier archived price-only coverage may contain interval
offers. Do not reuse the original samples as clean evidence.
See [source audit and exclusions](v2-backend-verification-status.md).

## 123 — Isolate repeated prices in fitting, 2026-12-22

Before evaluation. Following 121 and 122, keep all current V2
decisions of 120. Change only V2 calibration inputs for previously
released fixtures. Use one balanced line at the earliest receipt
per scope, as with 099. Preserve equal fixture weights, daily fit,
all outcome and timing restrictions, history, virtual choice rule
and closing comparison. Check reference predictions against 120
to 1e-8 on the same features. Use the long model with all prices
from 120 as matched control. Report five adjusted paired Brier
intervals, Brier vs price and V6, mean absolute probability changes,
choice overlap, return intervals and CLV. Keep 119 screen. A change
in historical profit alone is insufficient. No new prospective rule.

### 123 result — REJECTED

Protocol d13fe9b. Reproduced both original 120 predictions to
1e-8. Same 11,627 decisions. Reduced eligible V2 training pool
from 10,495 graded rows to 4,327 first observations, still requiring
release before each day. Identical training fixture counts and latest
release for every forecast. Changes below are absolute probability
differences averaged over decisions, in percentage points.

| Target | First / all graded | Mean change | Brier first / 120 / price / V6 | Adjusted interval vs 120 |
|---|---:|---:|---:|---:|
| Shots | 756/1349 | 1.539 | .255200 / .254952 / .250547 / .275870 | [-.001864, .002344] |
| On goal | 904/2312 | .675 | .250279 / .250220 / .248681 / .253239 | [-.000901, .000992] |
| Corners | 904/2339 | .482 | .250940 / .251168 / .248196 / .252381 | [-.000856, .000405] |
| First half | 904/2329 | 1.429 | .248346 / .248892 / .247058 / .249858 | [-.002580, .001493] |
| Second half | 859/2166 | .389 | .248521 / .248296 / .245718 / .248535 | [-.000311, .000745] |

| Target | Same key and side / 120 choices | ROI [95% interval] | Graded CLV / matched of graded | All CLV / matched of choices |
|---|---:|---:|---:|---:|
| Shots | 119/129 | -9.53% [-25.05%, +6.20%] | -3.24% 2/151 | +0.64% 21/178 |
| On goal | 173/189 | +10.99% [-4.25%, +26.18%] | unknown 0/189 | -0.35% 20/221 |
| Corners | 142/190 | -14.21% [-29.19%, +0.89%] | -1.21% 2/151 | +0.74% 5/160 |
| First half | 54/76 | -10.16% [-26.03%, +5.75%] | -1.04% 2/136 | +0.17% 22/165 |
| Second half | 169/226 | -4.75% [-18.46%, +8.57%] | +0.40% 2/212 | +0.40% 21/242 |

No comparison excluded zero. Small changes in probability can
change the set of positive-EV choices. Changing only the training
receipts retained a positive recent point estimate on goal, with
negative lower bound. No price benchmark beaten. No promotion.

## 122 — When the 120 choices first became possible, 2026-12-22

Diagnostic before looking at the split. Keep every 120 prediction,
action, grade and release fixed. For each of five targets partition
the selected fixtures by whether the exact winning selection in
the decision ranking occurred on the first observation of its
team or total scope. Check also whether the selected row occurred
at the first decision of the fixture and whether the same specific
offer already existed. Report choice counts, unknowns, wins and
unit profit, exact later prices and equal-weight Brier difference
against price on all earliest scope rows and separately the rest.
Reconcile sums to 120. No refit, changed selection, new eligibility,
threshold search, subgroup deployment or independent validation.

## 121 — Missing grades and older-season challenge to 120, 2026-12-22

Before evaluation. The positive shot-on-goal returns in 120 failed
the Brier screen. Check all five targets. Apply 114 bounds and 091
failure reasons on unchanged V2 predictions, comparing with the
shorter control. Report the return range under all missing grades,
exact CLV intersection, Brier bounds and control selections. No
replacement of labels. Separately test the identical 120 equations
on the 099 archive itself using chronological daily refits after
50 released fixtures, 113 release proxy, choice, price reference,
historical closing diagnostic and disjointness rules. Compare both
models to the quoted probability and to each other on paired games,
adjust paired intervals for five tests. Nonpositive ROI or worse
Brier than price contradicts transfer. Require adjusted paired
upper limit below zero and positive lower ROI limit for support.
Historical falsification only. No selection, tuning or promotion.

### 121 result — VERIFIED bounds, REJECTED transfer

Protocol 4762cdf. 120 V2 predictions pinned by five SHA-256 digests.
Return bounds hold if every unresolved choice is a loss or a win.
They are arithmetic limits, without sampling uncertainty. Brier
differences use internally consistent possible counts for each game
and bound each comparison separately. No inferred results are saved.

| Target | Unknown fixtures | Unknown picks | Missing receipt / half sum / no grade / integrity / unconfirmed | ROI bounds | Optimistic bootstrap lower | Short control ROI / graded of all |
|---|---:|---:|---:|---:|---:|---:|
| Shots | 30/282 | 18/129 | 10/6/2/0/0 | -20.05% to +7.25% | -9.61% | -1.36% 148/156 |
| On goal | 37/339 | 28/189 | 17/6/4/1/0 | +3.22% to +33.32% | +18.47% | +7.75% 220/241 |
| Corners | 37/339 | 17/190 | 9/7/1/0/0 | -24.22% to -7.13% | -20.87% | -16.87% 201/217 |
| First half | 37/339 | 11/76 | 8/1/2/0/0 | -24.30% to +4.09% | -16.54% | -14.73% 55/61 |
| Second half | 31/322 | 29/226 | 17/6/5/0/1 | -17.07% to +8.13% | -4.88% | -6.21% 198/227 |

| Target | Brier difference bounds vs price | vs short | vs V6 |
|---|---:|---:|---:|
| Shots | [-.000557, .009229] | [-.014566, -.005983] | [-.040003, -.003693] |
| On goal | [-.001629, .004392] | [-.002006, .002433] | [-.006576, .001284] |
| Corners | [-.000142, .005712] | [-.004587, -.002102] | [-.004799, .002664] |
| First half | [-.001521, .005463] | [-.000339, .001763] | [-.004952, .003789] |
| Second half | [-.002186, .007344] | [-.001291, -.000265] | [-.003231, .003123] |

The 16 shot-on-goal closing matches in 120 split into 14 without
verified receipts and two without labels. The 28 unresolved choices
cannot erase this period's aggregate profit even under complete loss.
This does not fix low closing coverage or the uncertain Brier result.

V1 from December 2025 to May 2026. 11,675 opening quotes, 10,866
after warm-up across five separate replays. Only the earliest
balanced offers are available here. The later V2 evaluation can
react to additional quotes. V1 assumes release after three hours.
There is no official V2 closing evidence in this earlier period.

| Target | Fixtures | Brier long / short / price | Adjusted paired interval | Long wins / picks | ROI [95% interval] | Historical CLV / pairs | Short ROI / picks |
|---|---:|---:|---:|---:|---:|---:|---:|
| Shots | 380 | .242083 / .241342 / .249926 | [-.000864, .002399] | 11/28 | -18.75% [-56.14%, +18.75%] | +3.01% 10 | -20.72% 39 |
| On goal | 788 | .248551 / .252174 / .248451 | [-.006481, -.000993] | 24/72 | -32.68% [-53.97%, -10.37%] | -1.49% 19 | -21.17% 107 |
| Corners | 882 | .253771 / .253888 / .248547 | [-.000940, .000706] | 310/633 | -7.14% [-14.80%, +0.19%] | +2.20% 98 | -2.89% 653 |
| First half | 788 | .254174 / .255847 / .245790 | [-.002820, -.000591] | 338/710 | -10.13% [-17.02%, -3.08%] | -0.04% 98 | -10.16% 727 |
| Second half | 788 | .249263 / .250016 / .247432 | [-.001818, .000240] | 141/310 | -13.99% [-24.55%, -3.35%] | +1.57% 88 | -13.77% 323 |

All five long models and all five short controls lost on older
matches. The positive shot-on-goal return in the recent sample
reversed. Timing, number of decisions and season changed together,
so this comparison cannot attribute the reversal to one cause.

### 122 result — VERIFIED attribution, UNPROVEN future returns

Protocol 3170467. Five prediction hashes and all five partitions
reconcile with 120. First means the first observation in the
eligible price sample for that fixture, statistic, period and
home, away or total scope. It need not be Unibet's actual opening.
Delta is model minus price Brier on all graded rows in the group,
averaged equally over fixtures within the group. Positive is worse.
Counts in the closing column are graded pairs over all pairs.

| Target | Observation | Graded prices | Delta | Choices / unknown | First decision / repeated offer | Wins | Profit units | Closes |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Shots | First | 756 | .005004 | 124/15 | 124/0 | 53 | -7.76 | 2/10 |
| Shots | Later | 593 | .006018 | 5/3 | 0/4 | 1 | -0.11 | 0/2 |
| On goal | First | 904 | .001551 | 171/23 | 171/0 | 84 | +29.62 | 0/12 |
| On goal | Later | 1408 | .002368 | 18/5 | 0/13 | 8 | +4.46 | 0/4 |
| Corners | First | 904 | .002491 | 143/13 | 143/0 | 55 | -25.86 | 2/9 |
| Corners | Later | 1435 | .004310 | 47/4 | 0/40 | 21 | -3.16 | 0/1 |
| First half | First | 904 | .002418 | 64/5 | 64/0 | 29 | -5.27 | 2/4 |
| First half | Later | 1425 | .000544 | 12/6 | 0/12 | 2 | -2.20 | 0/6 |
| Second half | First | 859 | .002517 | 102/5 | 100/0 | 41 | -15.55 | 1/2 |
| Second half | Later | 1307 | .003336 | 124/24 | 0/102 | 53 | +5.98 | 1/19 |

On goal, 29.62 of 34.08 net units came from the first observed
prices. Later choices alone cannot explain the reversal in 121.
Repeated observations can still affect training, and lead times
can differ. Neither timing group beat price on any Brier comparison.
This attribution supplies no new rule or independent evidence.

## 120 — Older information beyond recent venue history, 2026-12-22

Before outcome evaluation. At 14:51:34 UTC the read-only V6
history check found 15 fixtures inside seven days with supported
leagues, 10 Premier League and 5 A-League Men. 304 team history
fixture keys, 253 earlier receipts and 4,554 stats. Across all five
markets the smaller of the two role samples was 3, 4, 5, 6, 7, 8, 9
on 1, 5, 1, 1, 2, 3, 2 fixtures respectively. Zero future V6 scores.

Does a longer team memory improve prices beyond recent observations?
Use 119 decisions, grades and screen unchanged. Fit a separate
Gaussian process per team for production and allowance using the
most recent 60 released games, in both roles. Control keeps only
games within 120 days of kickoff. Both share baseline role means
of 2 sqrt(count + 3/8) from all games released before the UTC quote
day. Center production by role and allowance by the opposite role.
Fix unit observation noise and latent covariance of .16 times
2^(-days apart/365) plus .04 times 2^(-days apart/90) for identical
roles. Use the zero residual prior if no observations qualify.

Sum own production and opponent allowance posterior deviations on
the transformed scale with the appropriate baseline. Invert with
a floor at zero, add team means for totals. At the posted line
use (estimate minus line) / sqrt(line) plus the mean posterior
variance of contributing deviations. Both logistic price-offset
regressions use those two standardized features, price logit, log
lead hours, intercept, home and total indicators. Unit ridge, one
weight per match. Use 099 first balanced archive prices and daily
refits as in 119. As in 113 only inside the older archive use
kickoff plus three hours as a release proxy when building features.
For V2 require actual 091 releases and July 1 for 089. Report
coverage and paired differences across all five tests. No changes
to live features, scores or model registrations.

### 120 result — REJECTED

Protocol a614abf. Same 11,627 individual keys, release cutoffs,
grades, V6 and prices as 119. All had additional team history.
Median combined history across teams went from 10 to 120 for
shots and 9 to 120 for other targets. No market beat price on
equal-fixture Brier. Older history lowered loss relative to the
short history for shots and full-time corners with adjusted bounds
excluding zero. Both still lost money.

| Target | Brier long / short / price / V6 | Adjusted interval vs short | ROI [95% interval] | Graded CLV / matched of graded | All CLV / matched of choices |
|---|---:|---:|---:|---:|---:|
| Shots | .254952 / .265558 / .250547 / .275870 | [-.019716, -.002640] | -7.09% [-24.57%, +10.94%] | -3.24% 2/111 | +1.62% 12/129 |
| On goal | .250220 / .250081 / .248681 / .253239 | [-.002576, .002816] | +21.17% [+5.06%, +37.49%] | unknown 0/161 | +1.22% 16/189 |
| Corners | .251168 / .254820 / .248196 / .252381 | [-.006474, -.000925] | -16.77% [-30.68%, -2.69%] | -1.21% 2/173 | -0.91% 10/190 |
| First half | .248892 / .248174 / .247058 / .249858 | [-.001016, .002507] | -11.49% [-33.82%, +11.37%] | -1.04% 2/65 | +0.32% 10/76 |
| Second half | .248296 / .249145 / .245718 / .248535 | [-.002452, .000762] | -4.86% [-18.78%, +9.02%] | +0.40% 2/197 | +0.30% 21/226 |

Shots on goal had positive nominal ROI bounds on this previously
inspected sample. Neither the short model nor the market was beaten
on Brier. All 16 exact closing quotes were outside the graded set.
No independent confirmation, family-adjusted evidence or promotion.

## 119 — Ordered count likelihood at a pre-match price, 2026-12-22

Before outcome evaluation. Does the distance between realized counts
and a quoted line improve calibration compared with binary outcomes?
Use five separate full-time and half-corner tests from 104. Use the
first balanced 099 half-line at the earliest valid receipt per fixture
and scope for archive training. Require 089 grades. Include all
in-domain V2 081/082 anchors decided more than 15 minutes before
kickoff. Keep unknown grades in decisions. Require 091 and exact
period counts for V2 training and evaluation. No frozen 079 history
features, no replay of 097, no change to earlier artifacts.

At UTC day start train on strictly released fixtures. Weight each
fixture one across its prices. At half-line L anchor a latent normal
at 2 sqrt(L) + inverse normal CDF of quoted probability. With unit
scale this exactly reproduces price. Use thresholds 2 sqrt(k+0.5)
between k and k+1, lower endpoint negative infinity for zero counts.
Learn an additive location shift and a log scale bounded by tanh.
Both linear predictors have intercept, home, match total, log line
and log hours to kickoff. Standardize the two continuous features on
earlier fixtures with the same weights. Fixed ridge precision 10.
Fit the model by log probability of the actual integer. Fit the
identical control by log probability of the observed side only.

Use the 081 first choice, minimum 150 graded fixtures, better
match-averaged Brier than price, V6 and control, adjusted paired
upper bound below zero across five tests, at least 100 choices with
positive lower 95% return bound. Separate exact T-10 comparisons
before and after grading. Check coverage on 096's frozen missing
shot history keys. No tuning by line, venue or time. A historical
pass does not qualify a model for promotion.

### 119 result — REJECTED

Protocol d3699eb. All 11,627 decisions were in time. 10,495 prices
were graded. Match-weighted scores below, lower is better. The price
reference for one-sided shots is break-even. Corners use both sides.
Each return counts at most one unit per fixture within a test.

| Target | Archive fixtures / rows | V2 graded / prices / graded matches | Brier ordered / price / binary / V6 | Adjusted interval vs binary |
|---|---:|---:|---:|---:|
| Shots | 434 / 1302 | 1349 / 1532 / 252 | .252615 / .250547 / .251776 / .275870 | [-.001181, .003043] |
| On goal | 842 / 2526 | 2312 / 2560 / 302 | .255401 / .248681 / .253140 / .253239 | [-.000594, .005120] |
| Corners | 936 / 2795 | 2339 / 2587 / 302 | .249009 / .248196 / .249029 / .252381 | [-.001366, .001329] |
| First half | 842 / 2526 | 2329 / 2577 / 302 | .248901 / .247058 / .248220 / .249858 | [-.001303, .002655] |
| Second half | 842 / 2526 | 2166 / 2371 / 291 | .245306 / .245718 / .245542 / .248535 | [-.003332, .002910] |

| Target | ROI [95% interval] | Graded CLV / matched of graded | All CLV / matched of choices |
|---|---:|---:|---:|
| Shots | +8.00% [-100%, +116%] | unknown 0/2 | -1.78% 2/4 |
| On goal | +0.71% [-36.54%, +38.36%] | unknown 0/28 | -0.36% 19/49 |
| Corners | -3.95% [-15.68%, +7.72%] | -0.51% 1/259 | -1.67% 5/276 |
| First half | -8.64% [-22.47%, +5.23%] | -1.08% 1/178 | +0.95% 8/192 |
| Second half | -1.18% [-11.85%, +9.74%] | -1.00% 2/286 | +0.21% 21/317 |

The 096 sample had 693 missing total-shot role values. Exactly 78
decisions were inside the excluded final 15 minutes. All remaining
615 had forecasts on 447 offers across 119 fixtures. 483 had grades
on 362 offers across 96 fixtures. This is coverage of a separate
offline model. No changes to 079, 097 or immutable inputs.
Only second-half corners beat all three point estimates. None
excluded zero in either interval. The very low overlap of official
closing prices with verified grades prevents a useful CLV test.

## 118 — Training concentration in the prospective shot pair, 2026-12-22

Diagnostic only. After the new result receipts, reconstruct the
latest 097 shot pair and its exact parent under the frozen cutoff.
Require both model fingerprints, parent identity, 091 membership,
training digests, counts and coefficient vectors to match. Do not
replay, price or grade any observation with either fit.

Measure training mass per statistic with the actual 45-day decay
and within-fixture row fractions. Report Kish effective sample size
over fixture contributions, largest share and concentration across
the whole pair. Refit the same penalized coefficients in memory after
omitting each single eligible fixture, retaining the registered
minimum. Report coefficient ranges and the two intercept combinations
for shots and shots on goal. No new forecast, model, persistence,
threshold, selection, subgroup outcome check or change to 097.
These are deterministic sensitivity ranges, not confidence intervals.

### 118 result — VERIFIED concentration, UNPROVEN predictive value

Protocol 91ffd43. Hosted run 51083178787, cutoff 14:35:42 UTC,
pair frozen 14:40:24.487 UTC. Reconstructed both training digests
and both coefficient vectors within 1e-8, including the price
controls. 130 matching receipts per raw source. Of 149 fixtures
and 1,137 rows, 123 / 923 verified, 6 / 42 had inconsistent half
sums, 19 / 160 missing receipts and 1 / 12 unconfirmed final.
Fixture 16310992 had two kickoff times in 079. Three of its nine
samples use Oct 24 15:15 UTC and six Oct 25 16:15 UTC. The latter
matches the canonical fixture and is the first sample by score key,
which determines 079 decay. The original reproducer stopped here
because it assumed all starts were identical. The diagnostic now
reports mixed starts in 079 and reproduces its exact weight. 097
still requires the exact canonical kickoff and contains no such mix.
There were also 18 older kickoff rows among 54 corner samples for
that game in 078. No frozen input changed.

| Fit and target | Rows / fixtures | Weight | Effective fixtures | Largest fixture share |
|---|---:|---:|---:|---:|
| 079 shots | 18 / 2 | 1.21% | 2.00 | 50.00% |
| 079 on target | 1,119 / 149 | 98.79% | 126.74 | 1.42% |
| 097 shots | 18 / 2 | 1.70% | 2.00 | 50.00% |
| 097 on target | 905 / 123 | 98.30% | 119.12 | 2.00% |

| Term | 079 fitted [149 deletions] | 097 fitted [123 deletions] |
|---|---:|---:|
| Intercept | −.03395 [−.06699,−.00596] | −.15137 [−.18401,−.12060] |
| Type | .04229 [.02610,.04913] | .01178 [−.00339,.01610] |
| V6 residual | .07859 [.03396,.12235] | .04568 [.01621,.06559] |
| Role history | .12600 [.07980,.16281] | .04158 [.01649,.06619] |
| Shots intercept | −.07624 [−.10267,−.03347] | −.16314 [−.18592,−.11941] |
| On-target intercept | .00834 [−.03131,.03865] | −.13959 [−.18209,−.11678] |

Algebraic implication of the fitted 097 coefficients only. EV is
positive when the logit adjustment exceeds zero. Even with the role
feature at its cap of 2, the V6 probability must exceed break-even
by more than 17.51 percentage points for shots or 12.36 points on
target. Solve (−stat intercept − 2 × history weight) × 10 / residual
weight in percentage points before rounding. This limits opportunity
volume. No old prices scored. The actual forward frequency is unknown.

## 117 — Comparable operational lead times, 2026-12-22

Before outcome evaluation. After 116 measure how much the historical
contrast survives when the same opening definition applies to both
periods. Inventory of valid 099 forward receipts and 081 prices by
the six nonclosing checkpoint windows found these fixture counts
before training or grading. Count corner prices only with both
directions on a single receipt and line. No filtering by results.

| Hours before kickoff | Shots old / V2 | On target old / V2 | Corners old / V2 |
|---|---:|---:|---:|
| 60–84 | 131 / 2 | 717 / 181 | 801 / 189 |
| 36–60 | 263 / 61 | 496 / 186 | 580 / 187 |
| 18–36 | 56 / 213 | 56 / 238 | 56 / 238 |
| 6–18 | 50 / 0 | 50 / 0 | 50 / 0 |
| 1–6 | 1 / 190 | 1 / 206 | 5 / 206 |
| 15–50 minutes | 0 / 59 | 0 / 60 | 1 / 60 |

Use the first two adjacent operational windows together, 36h inclusive
to 84h exclusive, where at least 150 fixtures are possible in each era
for two markets. Total shots cannot meet this minimum. Report coverage
anyway. On both periods take the earliest eligible observed time per
fixture, statistic and scope. Require decision in the same window.
At ties take the most balanced over probability, then lowest line.
V1 from exact 099 receipts including repeats, two simultaneous sides
for corners, exact same-line historical closes only. V2 from 081.
No closing fields in the forecast input. Repeat the fixed 115 learner,
cutoffs, 50-fixture minimum for training, 091 verification, 113 archive
timing caveats and all 115 rejection requirements. No new promotion,
no parameter search. This only tests the effect of comparable sampling.

### 117 result — REJECTED, insufficient support for total shots

Protocol de2d573. 5,665 earlier opening prices, 5,046 after training
warm-up. 62 / 220 / 221 eligible V2 fixtures and 1,394 supported
quotes. After warm-up 716 forecasts, 670 grades. Median hours before
kickoff among forecasts, earlier / V2, were 58.53 / 51.48 for shots,
79.99 / 80.51 for shots on goal and 79.67 / 80.61 for corners.

| Target | Earlier prices / fixtures | Model / price / control Brier | Wins / choices | ROI [95% interval] | Historical CLV |
|---|---:|---|---:|---:|---:|
| Shots | 882 / 294 | .234089 / .249776 / .233059 | 12 / 22 | +0.45% [−39.96%, +38.37%] | −0.98% on 3 |
| Shots on goal | 1,977 / 659 | .245136 / .247486 / .245056 | 74 / 170 | −5.82% [−22.16%, +10.72%] | +3.03% on 30 |
| Corners | 2,187 / 733 | .248765 / .247754 / .249085 | 276 / 517 | −3.01% [−10.78%, +4.82%] | +1.95% on 44 |

| Target | V2 grades / fixtures | Model / price / control / V6 Brier | Wins / choices | ROI [95% interval] |
|---|---:|---|---:|---:|
| Shots | 12 / 4 | .200122 / .251714 / .227546 / .256004 | 1 / 1 | +1.07 units once, no interval |
| Shots on goal | 329 / 110 | .263194 / .249894 / .259734 / .246990 | 47 / 104 | −7.64% [−27.55%, +12.19%] |
| Corners | 329 / 110 | .255396 / .247738 / .251742 / .254154 | 42 / 87 | −7.15% [−27.55%, +13.51%] |

Adjusted Brier difference intervals in table order were
[−.002487,.005044], [−.001512,.001806], [−.002517,.001828] earlier,
and [−.041939,−.010431], [−.003047,.010231], [.000168,.007313]
in V2. No V2 official close on any of 1, 112 and 91 choices before
grading. All three V2 samples fell below 150 graded fixtures. Both
the choice of quotes and the daily training populations changed, so
this does not isolate a causal effect of earlier odds collection.

## 116 — First-price comparability, 2026-12-22

Diagnostic on the fixed 115 forecasts. No retraining, thresholds,
new selections, retention or policy changes. Classify each original
V2 choice by whether it was the earliest 081 observed anchor for
that fixture, scope and statistic, including observations before
warm-up. Group decisions at or inside 15 minutes separately. Treat
same-time duplicate openings as ambiguous. Compare counts, timing,
observed over rate and quoted break-even on the graded opening
forecasts to 115's earlier games. Give equal weight to fixtures.
Decompose realized units and closing pairs of existing choices.
The first recorded price need not be the bookmaker's true opening.
This tests comparability, not the returns of a replacement strategy.

### 116 result — VERIFIED attribution

Protocol 2413778. Times in hours are medians of fixture averages.
Over rates and quoted probabilities first averaged within fixtures.
Shots use break-even, corners use both sides. No ambiguous choices.

| Target | Earlier / later graded fixtures | Earlier / later hours | Earlier / later over rate | Earlier / later price |
|---|---:|---:|---:|---:|
| Shots | 380 / 156 | 58.4 / 19.3 | .38684 / .44231 | .50489 / .50877 |
| Shots on goal | 788 / 213 | 177.3 / 63.9 | .42809 / .50548 | .49822 / .49790 |
| Corners | 882 / 213 | 176.8 / 65.2 | .47222 / .49531 | .49800 / .49980 |

| V2 target | First graded / all and units | Repeat graded / all and units | Late graded / all and units | Exact closes by group |
|---|---:|---:|---:|---|
| Shots | 89 / 101 −2.91 | 6 / 6 +3.65 | 3 / 3 −0.86 | 7 / 0 / 0 |
| Shots on goal | 202 / 231 +20.77 | 4 / 5 −2.20 | 7 / 7 +3.24 | 16 / 1 / 0 |
| Corners | 192 / 212 −13.26 | 11 / 12 +2.64 | 8 / 8 −0.32 | 10 / 1 / 0 |

Repeats do not explain most of the on-target units. The timing gap
remains large even for first observations. Changing competitions,
releases and source coverage are possible confounders.

## 115 — Observed fixture congestion, 2026-12-22

Before outcome evaluation. Test whether recently observed matches
modify attacking or defending intensity differently across styles.
These are proxies for workload. Missing competitions, incomplete
histories and late receipts prevent interpreting gaps as true rest.
Use 105 views and strict release rules on V2 and separately the 113
earlier archive challenge with its proxy times. All three full-time
targets. No future schedules or unreleased outcomes.

For both sides sum weights 2^(−days to current kickoff / 4) over the
ten most recent released games. Also sum away-game weights and flag a
previous kickoff within four days. Use the same prior-day cutoff as
the profiles. Append six archive-standardized, ±3 clipped terms to
the 105 rich design. Include the product of the two overall loads
and each overall load times its own team's standardized production
and allowance for final-third entries, tackles and ball recoveries.
Keep the 105 Poisson specification and daily price offset. Compare
against the full 105 model by adding only the difference in count
tail logits between the augmented and interaction models.

Preserve the 081 rejection requirements on V2, including adjusted
paired intervals over three targets, and require positive return,
lower Brier than both price and 105 on the earlier games as well.
Report later exact prices separately. No deployment, changes to
forward scores or optimization on either season.

### 115 result — REJECTED

Protocol afda9ad. All 4,858 V2 and 6,138 earlier control predictions
matched 105 and the 113 control respectively. No changes in support.
V2 results with 091 verified outcomes, identical 105 price and V6
benchmarks. No graded choices had exact official closing prices.

| Target | Model / price / 105 Brier | Wins / choices | ROI [95% interval] | Price-only CLV / early choices |
|---|---|---:|---:|---:|
| Shots | .250008 / .251537 / .251558 | 50 / 98 | −0.12% [−19.83%, +18.99%] | +1.99% on 7 / 107 |
| Shots on goal | .24891648 / .24891607 / .24859761 | 113 / 213 | +10.24% [−3.57%, +24.52%] | +1.76% on 17 / 236 |
| Corners | .248447 / .247163 / .247280 | 104 / 211 | −5.18% [−18.40%, +7.84%] | −0.44% on 11 / 224 |

110, 243 and 232 choices before grading. Adjusted paired intervals
[−.004796,.001834], [−.002663,.003182], [−.002211,.004504].
Earlier archive below, with the same timing caveats as 113.

| Target | Model / price / 105 Brier | Wins / choices | ROI [95% interval] | Historical CLV |
|---|---|---:|---:|---:|
| Shots | .235917 / .249926 / .235952 | 9 / 14 | +28.29% [−25.14%, +76.71%] | +0.23% on 2 |
| Shots on goal | .245252 / .248451 / .245301 | 47 / 118 | −17.85% [−36.07%, +0.55%] | −5.93% on 31 |
| Corners | .250133 / .248547 / .250554 | 253 / 528 | −8.08% [−16.37%, −0.07%] | +3.18% on 85 |

Earlier adjusted intervals [−.001354,.001319], [−.001375,.001283],
[−.000942,.000097]. Total shots improved the mean Brier relative to
both controls in both periods, but the differences were uncertain.
The V2 return was negative. No target passed in both periods.

## 114 — Sensitivity to missing verified grades, 2026-12-22

Diagnostic on the fixed 112 predictions and choices. For each
statistic bound full-sample ROI if all missing grades become
available. Use one fixed choice per fixture, unit loss through
quoted profit. Report the 081 bootstrap lower limit even under
the optimistic extreme. Bound each equal-match mean Brier
difference against price, 105 and V6 separately. For a missing
fixture enumerate nonnegative integer home and away counts through
one above the largest floor of its lines, preserving consistency
across all prices for that statistic. No joint attainability claim
across comparisons or statistics. Count 091 failure reasons and
intersect with existing exact CLV coverage. No imputed grades,
retraining, choice changes, promotion or inference from extremes.

### 114 result — VERIFIED sensitivity, advantage UNPROVEN

Protocol 68af88b. These are bounds under completion of all unknown
grades on unchanged choices, not estimates of actual performance.
Every exact closing pair belongs to a choice lacking a verified grade.

| Target | Unknown fixtures / total | Unknown picks / total | Missing receipt / half sum / no grade / unconfirmed / hash | ROI range | Optimistic bootstrap lower |
|---|---:|---:|---:|---:|---:|
| Shots | 26 / 194 | 7 / 106 | 2 / 4 / 0 / 1 / 0 | −14.68% to −1.85% | −20.42% |
| Shots on goal | 34 / 258 | 30 / 241 | 18 / 8 / 3 / 1 / 0 | −2.53% to +22.80% | +9.55% |
| Corners | 34 / 258 | 26 / 239 | 14 / 7 / 3 / 1 / 1 | −12.79% to +7.66% | −4.56% |

| Target | Brier difference bounds vs price | vs 105 | vs V6 |
|---|---|---|---|
| Shots | [−.005413,.006662] | [−.001152,.001812] | [−.036061,.004423] |
| Shots on goal | [−.008118,.008724] | [−.003700,.003762] | [−.012147,.007074] |
| Corners | [−.005058,.007951] | [−.001462,.003405] | [−.010477,.004624] |

All 2 shot closes, 15 of 17 on-target closes and 11 of 13 corner
closes lack an identical receipt. Others lack a label in this capture.
Even best-case missing outcomes cannot rescue the ROI screen for
shots or corners. Each Brier ranking can reverse. The closure gap
does not justify relaxing 091 or assigning any grade.

## 113 — Earlier season falsification, 2026-12-22

Before outcome evaluation. Test both 105 and 112 on different
fixtures using 106's 099 historical openings for all three full-time
targets. Use only 105 archive statistics, never V2 inputs. Freeze
both count fits and 112's four rolling error blocks before Nov 1,
2025 UTC. Within V1 only, assume every grade and profile is released
at kickoff plus three hours. Use strict prior-day cutoffs for both.
Never use this proxy for V2 or forward evidence. Check for overlap
with the 081 fixture universe. Use 106 first balanced lines, daily
calibration after 50 fixtures, 081 first choice including its fixed
key tie-break. No access to later prices in forecasts. Reconstruct
the selected side's exact 099 closing price when available.

Report both models and compare 112 against 105. Track unit returns,
95% fixture bootstrap intervals and equal-match Brier vs price.
For 112 also report three-target adjusted paired intervals against
105. A nonpositive return or worse Brier than price contradicts
replication for that model and market. Require both intervals
strictly favorable to support the incremental feature. No V6 or
official closing evidence possible. This is a falsification test
on previously used archive data, never eligible for retention.

### 113 result — REJECTED transfer for shots on goal and corners

Protocol d51cf13. 4,181 prior games, 3,075 held out within those,
1,458 subsequent history games. 6,623 first prices, 6,138 after
warm-up. No 081 fixtures in training or replay. First forecasts in
December 2025, last in May 2026. All prices over-only for both shot
markets, so price is a break-even threshold including any margin.

| Target | Prices / games | Brier 112 / 105 / price | 105 wins / choices and ROI | 112 wins / choices and ROI [95% interval] | 112 historical CLV |
|---|---:|---|---:|---:|---:|
| Shots | 1,140 / 380 | .236636 / .235952 / .249926 | 6 / 10 +18.30% | 7 / 12 +16.92% [−37.25%, +71.33%] | +3.88% on 2 |
| Shots on goal | 2,364 / 788 | .245477 / .245301 / .248451 | 17 / 53 −36.62% | 21 / 57 −26.93% [−51.25%, −0.94%] | −4.79% on 24 |
| Corners | 2,634 / 882 | .251156 / .250554 / .248547 | 241 / 519 −11.20% | 253 / 555 −12.86% [−20.88%, −4.82%] | +2.10% on 83 |

105 ROI intervals [−43.10%, +78.10%], [−60.21%, −10.60%],
[−19.54%, −2.81%]. Corresponding historical closes 0, 22
(−5.67%) and 85 (+2.91%). Adjusted Brier difference intervals
[−.000513,.001957], [−.000345,.000695], [−.000116,.001333].
112 worsened all three means relative to 105. The estimated gain
on shots is inconclusive and did not recur in V2. Both methods lost
on shots on goal despite beating break-even Brier over all fixtures.
Differences include the time window, grade availability, and first
prices vs multiple receipts. No causal attribution to seasons.

## 112 — Conditional count distributions, 2026-12-22

Before outcome evaluation. Does the shape of the count distribution
carry information beyond both mean forecasts of 105? Use the same
105 sources, samples and full-time markets. Freeze a nonparametric
correction before V2, estimated on rolling held-out archive games.
Split sorted distinct eligible archive days into five consecutive
equal-size blocks. Use block one for warm-up. For each later block
refit the 105 count model only on earlier games ending (start+3h)
strictly before the block. Predict both sides on the block. As in
105 use prior-day history only. Preserve the archive release caveat.

Use the full interaction mean at home and away. For totals use the
sum and the observed joint total, preserving within-match dependence.
For each historical result k use the full Poisson probability interval
[F(k−1), F(k)] and integrate a uniform distribution across that jump.
For each V2 quote find 300 nearest historical fixtures by Euclidean
distance in eight coordinates standardized on those archive predictions.
Use both log means and, for each team, weighted variance for, variance
against and covariance of sqrt(count+3/8) on the same histories as 105.
Estimate the probability of exceeding the line by averaging the
fraction above its Poisson CDF across these intervals, same statistic
and scope. Clip probabilities at 1e-6 from either boundary.

Use the unchanged daily 105 interaction model as control. Add one
feature, corrected minus original interaction logit. Preserve 081
selection, three-way adjusted paired interval, price and V6 checks,
ROI gate and exact CLV coverage. No fitting on measured returns,
no subgroup search, no deployment.

### 112 result — REJECTED

Protocol 0e84d0a. Four held-out blocks covered 4,059 archive fixtures
per target. 5,639 archive games, 459 V2 history games. 6,517 supported
quotes. All 4,858 predictions after warm-up matched the exact 105
candidate probabilities in the control. 4,080 verified grades.

| Target | Grades / fixtures | Brier model / price / 105 / V6 | Wins / choices | ROI [95% interval] | Price-only CLV / early choices |
|---|---:|---|---:|---:|---:|
| Shots | 822 / 168 | .251919 / .251537 / .251558 / .265191 | 46 / 99 | −8.65% [−27.67%, +10.80%] | +7.75% on 2 / 102 |
| Shots on goal | 1,616 / 224 | .248460 / .248916 / .248598 / .252249 | 115 / 211 | +11.33% [−2.82%, +25.28%] | +2.65% on 17 / 234 |
| Corners | 1,642 / 224 | .248235 / .247163 / .247280 / .252030 | 108 / 213 | −2.15% [−15.23%, +10.79%] | −0.39% on 13 / 230 |

Adjusted paired intervals against 105 were [−.001913,.002657],
[−.003311,.003153] and [−.001571,.003375]. 106, 241 and 239
selections before grading. Zero official closes among graded choices.
The same inspected fixtures cannot establish replication of the
positive shots-on-goal estimate.

## Forward diagnostics by market, 2026-12-22

Each registered test still runs once on its full eligible population.
Descriptive slices use the same validated rows, within-fixture weights,
unit selections and strictly later T-10 prices. Unexpected stat-period
pairs invalidate integrity. Empty groups report null rates.

| Model and target | Rows | Match-average Brier model / price / V6 |
|---|---:|---|
| 078 corners ALL | 324 | .248248 / .248248 / .250877 |
| 078 corners 1ST | 324 | .246262 / .246262 / .244970 |
| 078 corners 2ND | 306 | .246378 / .246378 / .258668 |
| 079 shots on goal ALL | 27 | .239610 / .237024 / .225635 |
| 079 total shots ALL | 0 | — |

078 selected nothing. 079 price control .240178. Eight selections
across three fixtures returned −30.25%, six official closes averaged
+2.20%. Both 097 variants empty. SHA256 prefixes of sorted JSON after
excluding as_of and the new market_diagnostics before and after,
078, 079, 097 corners and 097 shots respectively, were 2e702652ec91e4f3,
2486bd810f3c6d87, d5b9c4a3ec95e147 and 97efbfeaf00b6b6d.

## 111 — Changes in listed shooter prices, 2026-12-22

Before outcome evaluation. Are revisions to player shot offers
informative beyond the team's own price movement? Only full-time
shots and shots on goal. No player wagers or lineup assumptions.
Use pinned 083 and 102 receipts, verified anchors at both ends.
For each fixed fixture, stat, scope and line compare each later
quote to its first eligible receipt, with identical event and
teams. Require the opening anchor to have been created before the
new receipt. At each receipt require at least five listed players
per team under 083. Reject conflicting participant ownership.

On each relevant side, freeze the initial top five by 083 rate,
using the line closest to 50% over, lower threshold on ties.
Measure movement only for identical participants and initial
lines, minimum three continuing on each relevant side. Add mean
change in log odds-implied Poisson intensity for continuing players
and fraction of original top-five intensity whose participant is
no longer listed. Average each signal across teams for totals.
Control includes current price logit, intercept, total indicator,
opening-to-current change in anchor logit and log hours elapsed
using log1p. Exclude first receipts and any missing inputs.

Use the 083 daily price-offset regression, 50 earlier graded
matches, 091 confirmed grades only. Apply unchanged 081 selection
and rejection screen, including three-way interval adjustment.
Report all and graded CLV separately. Smaller shot coverage already
limits this to diagnostics. No changes to prospective scoring.

### 111 result — REJECTED

Protocol c0bb077. Matched 1,304 later quotes on 260 fixtures
for shots on goal and 320 on 116 fixtures for shots. 123 later
quotes lacked stable ownership or sufficient same-line overlap.
382 anchors lacked enough listed players. After warmup, 1,012
predictions, 813 grades. No official CLV on graded selections.

| Target | Graded fixtures | Brier model / price / control / V6 | Wins / graded choices | ROI [95% interval] | Price-only CLV / early choices |
|---|---:|---|---:|---|---|
| Shots | 40 | .254772 / .253790 / .253466 / .268227 | 6 / 18 | −29.78% [−76.28%, +17.67%] | +2.13% on 8 / 27 |
| Shots on goal | 145 | .254958 / .246081 / .253721 / .248748 | 51 / 135 | −20.41% [−37.31%, −2.86%] | +0.29% on 19 / 160 |

Paired intervals vs the team price movement control
[-.014524,.019117] and [-.001161,.003831]. 34 and 162 choices
before grading. Neither target had the required 150 graded fixtures
or improved on price and control. No evidence for retention.

## 110 — Within-match ranking of simultaneous quotes, 2026-12-22

Before outcome evaluation. Test whether conditional ranking can
improve marginal estimates for shots, shots on goal and corners.
Require the three balanced 081 scopes from one receipt, decision
at last creation. Use 105 feature construction with 091 outcomes,
fixed prior count fits and daily price adjustment after 50 earlier
graded fixtures. No subset choice based on 109. Pointwise control
has the complete 105 predictors, including style interactions.

Conditional model uses identical features, price offset, unit ridge,
standardization and training dates. On prior triples with one winning
over, maximize softmax probability of the winner. With two, maximize
softmax of negated logits for the loser. All-win or all-loss triples
contribute zero rank information. Give each fixture unit weight
across its triples, including ties. This is a ranking surrogate
because team and total outcomes are dependent. At prediction, shift
the three fitted logits by a common constant so the sum of over
probabilities equals the pointwise control's predicted sum. Never
use the realized winner count or later lines in prediction.

Apply unchanged 081 first choice and historical rejection rules
including adjusted paired intervals. Report official CLV separately
for all and graded choices. This study cannot establish a forward edge.

### 110 result — REJECTED

Protocol 31ffdd4. 1,608 complete same-receipt triples, 4,824
forecasts with 4,062 grades. Maximum difference in total over
probability from the pointwise reference 9.44e-16.

| Target | Graded fixtures | Brier ranking / price / control / V6 | Wins / graded choices | ROI [95% interval] | Price-only CLV / early choices |
|---|---:|---|---:|---|---|
| Shots | 168 | .252551 / .251537 / .251438 / .265191 | 46 / 107 | −12.45% [−31.20%, +6.63%] | +6.85% on 4 / 109 |
| Shots on goal | 222 | .252102 / .248961 / .248069 / .252438 | 122 / 218 | +9.00% [−4.16%, +22.17%] | +0.97% on 17 / 240 |
| Corners | 222 | .247926 / .247313 / .247751 / .252560 | 108 / 203 | +0.10% [−12.94%, +13.20%] | +0.03% on 16 / 222 |

Paired intervals vs the pointwise model [-.000981,.003239],
[+.000482,+.007938], [-.002868,.003254]. 115, 247 and 230
choices before grading. No graded choice had official CLV.
Ranking made shots-on-goal probabilities measurably worse in
this sample despite positive historical profit.

## 109 — Attribute 105 gains to changed choices, 2026-12-22

Before comparison. How much of 105's profit would also be made
by its additive control? No retraining. Reconstruct the frozen
first positive selection independently for each model and target
from the pinned 105 forecasts, before seeing grade availability.
Require an exact reconstruction of the archived candidate. Include
all graded fixtures, assigning zero profit for abstentions. Report
identical key and side, different decisions on the same fixture,
and one-sided participation separately. No subset selection.

Primary diagnostic is profit difference per graded fixture.
Resample UTC kickoff calendar weeks as whole clusters, preserving
the fixture denominator, 50,000 draws with seed 109, family 95%
intervals across three targets. Also report candidate ROI with
its own stake denominator using the same week draws and unadjusted
95% bounds, leave-one-week-out ROI range, and exact one-sided
week sign-flip tail for incremental profit under independent
symmetric weekly differences. Few weeks and team overlap limit
inference. Descriptive only, no replacement of the 105 rejection,
forward family correction, or approval requirements.

### 109 result — VERIFIED attribution, UNPROVEN advantage

Protocol 5c4f80e. Reproduced 565 candidate choices and 507 grades
exactly. Independent SQL matched all keys and profits, including
506 control choices before grading. Eight kickoff weeks only.

| Target | Candidate vs additive units | Extra units / graded match [adjusted interval] | ROI 95% by week | Leave one week out ROI range | Weekly sign tail |
|---|---:|---|---|---|---:|
| Shots | −5.38 / −10.26 | +.02905 [−.13709, +.16975] | [−33.85%, +10.44%] | −11.56% to +1.85% | .34375 |
| Shots on goal | +20.31 / +7.85 | +.05563 [+.01594, +.10049] | [−3.39%, +24.78%] | +2.49% to +14.33% | .0078125 |
| Corners | −12.55 / −11.42 | −.00504 [−.09770, +.07762] | [−19.86%, +7.18%] | −12.03% to −2.38% | .55469 |

Shots on goal had 178 identical choices (+21.55 units), 34 different
choices (+.76 vs −15.91), two candidate-only (−2), six control-only
(+2.21) and four abstentions. Seven positive weekly differences, one
tie. Week 36 alone contributed +15.95 of +20.31. Evidence of smaller
losses on changed decisions is distinct from positive absolute returns.
Even the exploratory .0078125 tail would be 1 after Bonferroni with
458 tests. This is post-selection analysis of inspected outcomes.

## 108 — Missing-history stress test, 2026-12-22

Before evaluation. How much does missing recent form affect the
105 estimates? Keep the count models and pricing regressions
identical. At inference only, remove all games kicking off in
the preceding 40 days of each quote day, separately for both
teams. Maintain the exact release, weighting and minimum history
rules. No change to prior fit data or price inputs. Check that the
unmasked run reproduces every pinned 105 probability to 1e-8.
Report how many quotes lose support, absolute probability changes,
and difference in fixture-averaged Brier on the identical verified
keys for all three targets. Adjust paired intervals as in 081.
The stress is deliberately more severe than a gap followed by a
fresh match. No new selection rule, ROI, or promotion. Do not
interpret a difference containing zero as evidence of improvement.

### 108 result — VERIFIED sensitivity, UNPROVEN accuracy impact

Protocol f7ef50f. `python -u scripts/offline_v2/run_history_gap.py`
reproduced all 4,858 original keys with maximum absolute error
5.56e-17. 102 lost support under the simulated gap. Among 4,756
comparable prices, 975 moved by at least five percentage points.

| Target | Lost / original | Mean / 90th percentile absolute change (pp) | Paired grades / fixtures | Brier gap / original | Adjusted difference interval |
|---|---:|---:|---:|---:|---:|
| Shots | 24 / 1,038 | 2.40 / 5.94 | 804 / 164 | .249427 / .250670 | [−.006714, +.004406] |
| Shots on goal | 39 / 1,897 | 3.14 / 7.00 | 1,583 / 220 | .253216 / .248719 | [−.000332, +.009439] |
| Corners | 39 / 1,923 | 3.18 / 7.02 | 1,609 / 220 | .250169 / .246554 | [−.001599, +.008802] |

Earlier form alone changed many estimates. No adjusted interval
excludes zero. This does not quantify the benefit of the particular
21 added fixtures and does not change the rejection of 105.

## 107 — Recover missing A-League history, 2026-12-22

Source coverage only. No pricing, retroactive scores or ROI. Eight
teams in the next 19 fixtures have no detailed final in over 40
days. Recover actual matches for league 136 from the missing
Nov 9 to Dec 18 dates, starting with the most recent. Use the
configured real-time tournament and statistics provider. Require
finished regulation events, exact team and match identity, consistent
raw and numeric labels for all three targets and both halves,
half sums and feasible counts. Missing data stay unknown. Keep
actual availability after receipt, never backdate results. Keep
historical inputs frozen and only add previously absent fixtures.

Boundary clarification from source metadata, before import. The
Dec 18 category feed also contains three Dec 19 UTC kickoffs that
are absent from V2. Include those fixtures subject to the same
checks. Deduplicate adjacent feeds by event ID, checking actual
kickoff, team IDs and scores. No Dec 20 or later kickoffs.

### 107 result — VERIFIED 21 fixtures, PARTIAL wider coverage

Protocol 5090424. `python -u scripts/offline_v2/capture_missing_history.py`
read 40 dates and 21 statistics responses from the configured
real-time provider, leaving 341 requests on the tested quota.
41 schedule rows, 22 IDs, one postponed (16541552). The others
passed ID, regulation score, release and 091 checks plus exact
side, total and half validation. 18 kickoffs inside the 40-day
gap and three Dec 19. The receipt batch digest was
`7120d738eec080ef335e1897687b2c2905e327a72945d1a19f875b841f6ff583`.

Read-only preflight, then insert-only recovery and record equality
check across 5,668 documents. 5,542 statistics, including 189
canonical values per requested target. Available Dec 22 from
09:18:24.845 to 09:19:46.525 UTC. No incidents or shot maps
collected. No price, closing, frozen score or forward bet for
these IDs in V2. This changes future history only. No updates
to the pinned inputs above. See [backend](v2-backend-verification-status.md).

## 106 — Transfer of style calibration across seasons, 2026-12-22

Before outcome evaluation. Does the 105 interaction carry over
when the entire calibration is fixed before the first V2 quote?
One run for each of the same three full-time statistics, without
selecting on 105 returns. Fit the two count models and PCA once on
105 archive histories ending before Nov 1, 2025 UTC. Form training
features for the price regression using only subsequent 099 data.
Use one earliest valid timestamp per market scope and fixture and
the closest line to 50% over at that timestamp, lower line first
on ties. Use both sides for corners and over only for shots.
Historical profile updates within the archive use kickoff plus
three hours as in 092, a proxy for training only. No pre-July
test claims. Actual 089 release boundary applies to all V2 forecasts.

Fit the same two 105 price-offset models with unit fixture weights
and minimum 50 matches on the earlier calibration sample only.
Freeze both layers. Allow released prior matches to update the last
ten game profiles, with 091 and 105 checks. Score all supported
081 anchors at creation, no V2 calibration warm-up or refitting.
Use the 081 rejection requirements with adjusted paired intervals,
earliest selections, and separate official CLV for all and graded
choices. This is a sensitivity test on inspected history, no new
confirmation or promotion even if results are positive.

### 106 result — REJECTED

Protocol e93bf10. 6,974 team rows for the count models. 6,623
earlier price observations for calibration. All training releases
July 1 UTC. 6,517 V2 prices and 5,661 grades.

| Target | Seed prices / fixtures | Graded fixtures | Brier model / price / additive / V6 | Wins / graded choices | ROI [95% interval] | Price-only CLV / early choices |
|---|---:|---:|---|---:|---:|---:|
| Shots | 1,302 / 434 | 238 | .256600 / .250300 / .256610 / .269910 | 10 / 20 | −3.90% [−44.50%, +37.40%] | +6.45% on 1 / 24 |
| Shots on goal | 2,526 / 842 | 284 | .251320 / .248504 / .250991 / .252489 | 16 / 29 | +22.21% [−18.45%, +62.55%] | +3.73% on 4 / 35 |
| Corners | 2,795 / 936 | 284 | .247019 / .248205 / .247126 / .251784 | 44 / 86 | −2.43% [−23.13%, +17.49%] | +0.21% on 7 / 91 |

Paired intervals vs additive [-.000029,.000010], [-.000400,.001056]
and [-.000541,.000349]. Before grading 25, 37 and 97 choices.
One graded corner choice had an official close, zero CLV. None
on the other two markets. All three missed the selection minimum.

Diagnostic comparison after evaluation. All 4,858 keys from 105
matched, including the same 4,080 grades. On those exact shot-on-goal
prices, Brier .251606 for 106, .248598 for 105, .248916 for price.
Only 17 identical graded first selections between the two runs.
Both the count training boundary and price calibration changed.
This weakens the case for transfer. No independent replication.

## 105 — Opponent style interactions, 2026-12-22

Before outcome evaluation. Test whether a team's style interacts
with its opponent beyond additive effects. Three full-match targets
from 081, with 089 archive counts and 091 verified V2 grades. Use
092 history windows and releases. Keep only complete histories
with integer half sums. Add passes, successful crosses, successful
long balls, final-third entries, throw-ins, ball recoveries, tackles,
interceptions, dispossessions and goal kicks to the six 092 counts.
Check the numerator against the numeric raw value for ratio displays
in V2. Same 091 receipt required. Archive uses pinned normalized
team counts, with the same timestamp limitations as 092.

On prior archive games standardize the 32 production and allowance
averages for a team. Learn eight principal components on these
profiles without labels. Use the same frozen transform for both
teams. Fit Poisson regressions on team counts with home indicator
and all standardized profiles for both sides. Additional model
includes all 64 products of opposing standardized principal scores.
Clip standardized values at ±3 before multiplication. Fixed sklearn
PoissonRegressor alpha=1 for both. Freeze both before scoring V2.

Use 092 daily price-offset control and its single incremental
logit-difference feature. Require 50 earlier graded fixtures.
Preserve 081 first-choice, adjusted paired and ROI rejection
criteria and later exact CLV reporting on both graded and all
choices. No tuning on results or deployment.

### 105 result — REJECTED

Protocol 99d041b. 566/567 exact 091 receipts had complete numeric
details. After consistency checks 459 V2 history fixtures and
5,639 archive fixtures, 9,848 training rows. Eight components
explained 74.04% of standardized historical profile variance.
6,517 supported prices, 4,858 after warmup and 4,080 graded.

| Target | Graded / matches | Brier model / price / additive / V6 | Wins / graded choices | ROI [95% interval] | Price-only CLV / early choices |
|---|---:|---|---:|---:|---:|
| Shots | 822 / 168 | .251558 / .251537 / .249943 / .265191 | 41 / 86 | −6.26% [−26.95%, +14.78%] | +5.00% on 1 / 85 |
| Shots on goal | 1,616 / 224 | .248598 / .248916 / .250109 / .252249 | 114 / 214 | +9.49% [−4.23%, +23.24%] | +1.63% on 18 / 238 |
| Corners | 1,642 / 224 | .247280 / .247163 / .248030 / .252030 | 101 / 207 | −6.06% [−19.27%, +7.33%] | −1.58% on 10 / 222 |

Paired intervals vs the additive control [-.004021,.007282],
[-.005509,.002538], [-.005007,.003632]. 90, 245 and 230 choices
before grading. No graded choice had an official close. Shots on
goal improved on all three mean Brier scores but the adjusted
paired and ROI intervals include zero. September and October alone
accounted for 202/214 graded choices and +24.52 of the +20.31 units.
No prospective evidence or retention.

## 104 — Persistent team errors in quoted probabilities, 2026-12-22

Before outcome evaluation. Does the market persistently misprice the
same team's production or allowance, after accounting for the odds?
Test the five 100 stat-period pairs separately. Start with all 099
first prices with 089 grades, ignoring closing fields. Use only 081
and 082 in-domain anchors created more than 15 minutes before kickoff,
whether or not a later close exists. At each UTC quote day refit
using only earlier-day prices whose grades are available strictly
before the day. For V2 grades require 091 and verified half counts.
Each fixture has weight one across all its training quotes.

Control is price-offset logistic regression, unit ridge on intercept,
home, match total and logit price. Use two-sided proportional removal
on corners and reciprocal odds on shots. Add partially pooled team
effects on log odds, separate for attacking and conceding. Unit ridge
on coefficients with fixed scale 0.20 for each role, unseen teams
zero. For totals add both teams' production and allowance effects
divided by sqrt(2), preserving prior variance. No tuning or selection
by team, competition, period or thresholds.

Apply unchanged 081 first-choice, ROI and paired rejection rules
with five-way interval adjustment. Record all-price and graded
official closing comparisons separately. Historical rejection only,
no change to prospective models or approval requirements.

### 104 result — REJECTED

Protocol 29e757e. The five daily fits started with 434, 842, 936,
842 and 842 distinct archive matches and finished with 686, 1,144,
1,238, 1,144 and 1,133. 11,627 predictions, 10,495 graded.

| Target | Graded matches | Brier model / price / control / V6 | Wins / graded choices | ROI [95% interval] | Price-only CLV / choices |
|---|---:|---|---:|---:|---:|
| Shots | 252 | .252708 / .250547 / .252543 / .275870 | 0 / 0 | missing | none |
| Shots on goal | 302 | .254097 / .248681 / .254268 / .253239 | 0 / 1 | −100%, single choice | missing on 1 |
| Corners | 302 | .248817 / .248196 / .248107 / .252381 | 100 / 191 | −4.65% [−17.68%, +8.29%] | +0.09% on 14 / 211 |
| Corners 1H | 302 | .249294 / .247058 / .248615 / .249858 | 53 / 105 | −12.65% [−29.50%, +3.70%] | −1.20% on 2 / 111 |
| Corners 2H | 291 | .245039 / .245718 / .244570 / .248535 | 71 / 132 | −3.55% [−18.76%, +11.60%] | +2.34% on 3 / 140 |

Paired intervals vs control in order [-.001164,.001477],
[-.001700,.001312], [-.000359,.001822], [-.000414,.001799],
[-.000632,.001587]. Only second-half corners beat the raw price
on mean loss, and shared calibration was better. One graded choice
with CLV per corner period, respectively zero, zero and +1.25%.
No evidence to retain any team-specific adjustment.

## 103 — Opposing goalkeeper saves and scoring, 2026-12-22

Before outcome evaluation. Does the difference between the quoted
shots-on-goal volume and the sum of scoring and opposing goalkeeper
save volumes provide information beyond scoring alone? One primary
target, full-time shots on goal. No bets or grading on saves or goals.
Use only 102 verified one-sided anchors. Simultaneous goals for the
shooting team plus saves by the opposite team, or both match totals
for an all-market quote. Strict event, role and label matching. Require
open pre-match full-time half-lines. Reject conflicting prices and
nonmonotone ladders. Require both sides on goals, only over on saves.

Use the half-line closest to 50% implied over probability for each
companion, lower line breaks ties. Remove proportional goal margin.
Convert all three probabilities to count indices via inverse Poisson
tails. These are proxies. One-sided margins and different provider
definitions prevent an exact accounting identity. Baseline 083 daily
ridge with price offset, price logit, intercept, match indicator and
goals divided by direct shot-on-goal intensity. Add one feature,
(goals + saves - direct) divided by sqrt(direct). 50 previously graded
matches, unit fixture weights. Freeze at anchor creation. Only 091
verified outcomes after selection. No conditioning on subsequent
prices. Use unchanged 081 first-choice, paired and ROI rejection
rules including its three-way interval adjustment. Record all-price
and graded CLV separately. No forward deployment on this historical test.

### 103 result — REJECTED

Protocol 52480d1. 2,489 matched anchors across 346 fixtures and
141 without a usable opposing save market. After the 50-match
warmup, 1,867 predictions, 1,633 graded across 243 fixtures.
Equal-match Brier .253454 vs price .249557, goals control .252911,
V6 .253852. Adjusted paired difference vs control [-.001152,.002408].
113 wins on 236 graded first choices, +3.06 units, +1.30% ROI
[−11.95%, +14.97%]. No official CLV on these graded choices.

Of 263 choices before grading, 256 had at least 15 minutes left,
17 had exact later official quotes, mean +2.74%. All 17 were Dec
20–21. 15 failed identical receipt linkage in 091. Two had no
grade in the frozen input. Do not mix this small price sample with
the ROI cohort. Neither the primary nor incremental test passed.

## 102 — Audit raw Kambi shot markets, 2026-12-22

Before any dependent training. Check whether 081's one-sided shot
markets are an extraction artifact. Reconcile all 902 Kambi receipts
with 083 by event, kickoff, match, receipt and source hash. Inventory
over/under type 6 criteria and explicit full-time shot criteria. Check
event state, offer, side, period, team label, line, executable price
and change time against the 081/083 anchors. Check for an opposing
quote at the same instant even on another offer. Record interval
availability separately. Do not mix individual, interval, team or
match markets. Do not infer a price from a missing side. Data audit
only, no ROI or model evaluation.

### 102 result — VERIFIED one-sided source, PARTIAL linkage

Protocol 5c3be61. Captured 902 projections, hash
87824562f015e4c6e63629e6c4a5d6f9d32009ca43a1a8d19a6cdee4785dad6a.
All matched the 083 metadata including the stored payload digest,
897 passed event and source-time checks. The subset projection does
not permit independent hashing of the full payload. Fifty criteria,
no unclassified shot label. The six full-time team and match shot
criteria contained 6,091 shots and 11,541 shots-on-goal outcomes,
all OT_OVER. 16 events had interval quotes. No inferred unders.

| Target | Anchors | Rejected receipt | No verified line | Exact price and side / fixtures |
|---|---:|---:|---:|---:|
| Shots | 1,640 | 12 | 13 | 1,615 / 289 |
| Shots on goal | 2,671 | 15 | 26 | 2,630 / 346 |

109 raw offers excluded on label. No conflicting matched price or
opposite quote. Goalkeeper saves were available at match or team
level under three distinct criteria, also one-sided. These are
potential predictors only, never substitutes for canonical grades.

## 101 — Corner margin stress, 2026-12-22

After 100. Diagnostic only. The increase in second-half overround
was observed before this plan. No hypothesis test of profitability,
reselection, gate changes, new weights or deployment. Use 100 on
all three corner periods separately. Aggregate overround 1/over +
1/under - 1 by kickoff month UTC and scope, taking a median of
per-fixture medians over all eligible early decisions. Report changes
within identical fixture/line/scope/period from first to last quote
as a separate check. One-sided shot prices cannot identify overround.

Fix every original selection, probability and side. Preserve the
margin-free probability ratio. Replace its overround with the observed
December fixture-median for its period and scope. No rounding to
bookmaker ticks. Count retained positive EVs among all original picks
and report theoretical flat-stake return on the entire unchanged
graded set. Never use prices from December as earlier features.
Also record implied maximum tolerable overround per selection.

### 101 result — VERIFIED sensitivity, no new model

Protocol c97bf19. December through the pinned Dec 21 cutoff only.
All 768 fixed choices were unders on match totals. August, December
and maximum tolerable margins are medians. December has only 20
fixtures for full and 1H totals and 19 for 2H.

| Corners | August / December | Max tolerable | Median EV original / scenario | Positive after repricing | ROI original / theoretical, all graded choices |
|---|---:|---:|---:|---:|---:|
| Full | 8.70% / 8.76% | 11.14% | +2.09% / +2.19% | 325 / 325 | -1.91% / -1.91% on 292 |
| 1H | 9.54% / 11.47% | 11.91% | +2.05% / +0.39% | 243 / 303 | -14.10% / -15.64% on 283 |
| 2H | 7.86% / 11.44% | 8.78% | +0.76% / -2.38% | 0 / 140 | +4.74% / +1.44% on 136 |

Within the same line, first-to-last median change was zero in each
period. Changes above one percentage point in absolute value occurred
on 0/780, 10/799 and 14/731 repeated lines respectively. The 2H
signal was smaller than the observed change across months. The +1.44%
scenario uses the original graded choices regardless of repriced EV.
There would be no 2H selections with positive EV under this scenario.
No inference about price causality, future returns or shot margins.

## 100 — Transfer early-to-close movement across seasons, 2026-12-22

Before fitting. Does the closing price movement of an exact historical
line transfer to the next season? Use 099 prices with 089 archive
counts, including both corner halves. Test on the disjoint 081 and 082
V6 in-domain price keys with 091 corroborated outcomes. Require more
than 15 minutes until kickoff at score creation. Keep all eligible
quotes even if no subsequent price or outcome exists. No fitting on V2.

Separate fixed models for shots, shots on goal and three corner periods.
Use simultaneous two-sided margin removal for corners, one-sided
break-even for shots. On historical matched prices estimate the
change in logit probability by unit ridge with an unpenalized mean,
standardized using equal match weights. Predictors are price logit,
its square, home and total flags, log line, log(1 + hours to kickoff),
and price logit interacted with lead time and log line. Require 50
historical paired fixtures. Fit a shared 087 logistic calibration on
all early historical quotes including those without a close. Apply
it to shifted and unchanged prices. No tuning on returns.

Check movement against no change on all available later exact
official closing pairs, in probability space. Require at least 150
matched fixtures and below-zero upper paired MSE difference bound.
Keep 081 first positive selection and historical gates, correcting
both paired comparisons over five tests. Show outcome-free CLV
separately. The 22 V2 fixtures with any official close already rule
out qualification. A rejection study only. No promotion or change
to the forward registry.

### 100 result — REJECTED

Protocol 1bd3738. Use 099 and 089 from the pinned files plus
raw_counts for both halves. Release July 1 is inferred from historical
metadata. 10,042 matched early and closing probability pairs.
Decision time is the original V6 creation time. No preselection on
the future availability of another quote. Same 091 grade restrictions.

| Target | Archive early / paired | Graded / matches | Brier shifted / price / control / V6 | Wins / graded picks | ROI [95% interval] |
|---|---:|---:|---:|---:|---:|
| Shots | 5,655 / 1,284 | 1,349 / 252 | .253693 / .250547 / .253652 / .275870 | 0 / 0 | n/a |
| Shots on goal | 10,003 / 1,413 | 2,312 / 302 | .257037 / .248681 / .256773 / .253239 | 0 / 0 | n/a |
| Corners | 21,274 / 3,229 | 2,339 / 302 | .248073 / .248196 / .247995 / .252381 | 156 / 292 | -1.91% [-12.47%, +8.63%] |
| Corners 1H | 12,162 / 1,998 | 2,329 / 302 | .249750 / .247058 / .249543 / .249858 | 136 / 283 | -14.10% [-24.52%, -3.52%] |
| Corners 2H | 13,099 / 2,118 | 2,166 / 291 | .244360 / .245718 / .244441 / .248535 | 82 / 136 | +4.74% [-9.72%, +18.93%] |

| Target | V2 pairs / fixtures | Shifted / unchanged MSE x 1e6 | Adjusted paired MSE difference interval x 1e6 | Price-only CLV / selections |
|---|---:|---:|---:|---:|
| Shots | 130 / 21 | 855.24 / 785.32 | [12.83,128.22] | n/a |
| Shots on goal | 150 / 22 | 945.44 / 752.11 | [32.99,352.93] | n/a |
| Corners | 150 / 22 | 255.45 / 187.48 | [-13.46,149.65] | -0.87% on 19 / 325 |
| Corners 1H | 150 / 22 | 153.34 / 109.55 | [1.55,86.90] | -2.04% on 5 / 303 |
| Corners 2H | 138 / 21 | 106.41 / 64.95 | [14.43,75.42] | missing on 140 |

All five movement forecasts lost to no change. All paired Brier
intervals vs calibration crossed zero. Only two graded full-time and
two graded first-half picks had official CLV. Every selection was
under on the match total. All 140 second-half choices were in August
through October. No positive EV among the 21 fixtures with second-half
early and closing quotes. Zero CLV comparisons here is not a join error.

## 099 — Historical snapshot recovery, 2026-12-22

Inventory only. Compare exact forward snapshots against the prior
primary price universe. Use the same supported competitions as 081.
Require 089 fixture, exact kickoff, team IDs, event, league and both
names matched to a V1 exact-ID market record. Discard multi-event
fixtures and event collisions. Parse naive archive times as UTC.
Only forward prices more than 15 minutes before kickoff, positive
half-lines, over or under on corners and over on shots. Reject
conflicting odds for the same key and instant. Keep the first price
per distinct side and line for coverage counts. Link only an identical
later closing key, nearest to ten minutes, between five and fifteen
minutes before kickoff. Report duplicates and missing market blocks
separately. No imputed prices, labels, fitting, ROI, or V2 official
closing credit. No claim these are new independent fixtures.

### 099 result — VERIFIED archive inventory

Protocol a6c9d18. `python scripts/offline_v2/recover_archive_prices.py`.
Hash-locked V1 market_lines and market_snapshots and 089 verified
counts. DuckDB grouped 545,321 receipt instants with 8,735 repeated
rows and rejected 639 ambiguous or invalid instants. Kept only
the first valid forward price per identity, paired with the closest
eligible closing instant to T-10, earlier first on ties. V1 stores
naive timestamps interpreted as UTC by its coverage builder. An
initial local-zone exploratory query was discarded. Excluded fixture
15592862 with two event IDs. No V2 official CLV credit.

| Target | Forward / fixtures | Paired / fixtures | Missing block forward / fixtures | Missing block paired / fixtures |
|---|---:|---:|---:|---:|
| Shots | 5,655 / 434 | 1,284 / 90 | 852 / 46 | 495 / 27 |
| Shots on goal | 10,003 / 842 | 1,413 / 140 | 570 / 52 | 348 / 32 |
| Corners | 42,548 / 936 | 6,458 / 140 | 96 / 2 | 96 / 2 |
| Corners 1H | 24,324 / 842 | 3,996 / 140 | 1,136 / 38 | 752 / 25 |
| Corners 2H | 26,198 / 842 | 4,236 / 140 | 1,684 / 54 | 1,034 / 33 |

108,728 first prices across 936 fixtures, 17,387 later quotes on 140.
4,338 first prices in fixture/event/stat/period blocks absent from
the exact primary market table on 54 fixtures, 2,725 paired on 33.
Explicit forward and closing labels are historical metadata only.
These dates remain inspected history. No overlap between 089 archive
IDs and the 347 fixtures in 081. Output historical_prices.parquet
SHA256 a0c87be0f1daea2828d523bac4fb475fdce7535ef321bf0e5291bc7a3d040362.

## 098 — Shot quality distribution matchup, 2026-12-22

Before outcome evaluation. Does an attacking side typically create
the kinds of shots its next opponent concedes? Test distributional
overlap beyond volume and mean expected goals. Use only 095 validated
maps and 089/091 verified counts. Three separate full-time in-domain
081 targets, same release and outcome restrictions as 096. At the
UTC start of each quote day use up to ten most recent released maps
per team, minimum five, 90-day half-life by kickoff. Never use a
target match's own shots. Use the same prior games for all inputs.

Bucket individual attempts by xG in [0,.05), [.05,.15), [.15,.30)
and [.30,1]. For attack and opposing allowance separately, weight
counts by match recency then add 0.5 per bin. Use probability
histograms p and q. Additional features are overlap sum sqrt(p*q)
and matched dangerous mass sum sqrt(p*q) in the two highest bins.
Average these and the mean per-shot xG across sides for match prices.
The control includes price logit, intercept, total indicator, mean
quality and the gap of expected target volume to line over sqrt(line).
Use the average of weighted attack and opponent allowance for volume
and quality. Sum volumes across the relevant sides.

Use the frozen 083 price-offset regression, 50 previously graded
matches per target, and 081 first-choice and rejection rules unchanged.
Report later exact T-10 prices separately. Reused history can reject
the hypothesis but cannot establish a forward advantage.

### 098 result — REJECTED

Protocol 4a9f3e6. 3,098 complete verified maps, 2,804 missing, 484
incomplete, eight conflicting and one unmatched attempts count. No
current fixture in its history. Pre-July dates inferred from savedAt
and file metadata. Same historical caveats as 095.

| Target | Supported / matches | Graded / matches | Brier model / price / control / V6 | Wins / graded picks | ROI [95% interval] | Price-only CLV / early picks |
|---|---:|---:|---:|---:|---:|---:|
| Shots | 1,544 / 271 | 849 / 172 | .252772 / .251654 / .252400 / .266615 | 39 / 88 | -13.17% [-33.24%, +7.67%] | missing on 90 |
| Shots on goal | 2,367 / 302 | 1,545 / 212 | .253420 / .249487 / .252994 / .254881 | 102 / 203 | +5.04% [-9.31%, +19.54%] | +3.75% on 17 / 221 |
| Corners | 2,377 / 302 | 1,554 / 212 | .250166 / .247171 / .249400 / .252852 | 94 / 199 | -8.22% [-21.70%, +5.20%] | -1.28% on 14 / 213 |

Paired intervals vs the volume and quality control [-.005050,.005847],
[-.002755,.003772], [-.003731,.005487]. 94, 229 and 221 choices before
grading. None of the graded choices had official closing evidence.
Positive shots-on-goal ROI is compatible with a loss. Each target
improved on frozen V6 but lost to price and the matched control.

## 097 — Prospective training receipt comparison, 2026-12-22

Before fitting. Does requiring same-receipt regulation results and
corroborated side counts improve future probability estimates compared
with the identical learner trained under its existing criteria?
Two independent prospective shadow comparisons, 078 corners and 079
shots. For each new original training digest, reconstruct membership
under its frozen cutoff. Require exact agreement with that digest.
Keep a fixture only if all three statistics satisfy 091 and all
periods and sides used in training match the raw values. No time
tolerance, no backfilling. Keep original eligibility, variables,
weights, fitting rules and sample minima. Save a separate immutable
pair with the original fit for the same cutoff. Never score historical
prices. Stop scoring on insufficient verified history for a new digest.

On future quotes, require both fits to predate the price and support
the statistic. Compare on identical observed prices, before kickoff.
Require lower paired match-averaged Brier than original fit, V6 and
market plus both calibrated price controls for shots. Every positive
EV observation carries one virtual unit. At least 300 graded positive
observations on 150 matches, positive mean official strictly later
T-10 CLV with at least 80% coverage on earlier selections, positive
95% match-cluster ROI lower bound and adjusted one-sided p below .05
using 458 comparisons or the larger final family. Require clean audits,
independent confirmation and manual review. No automatic promotion.
Loss of coverage and the risk of excluding hard-to-verify competitions
are the main limitations. No selection using observed test results.

### 097 initial pairs — VERIFIED fits, UNPROVEN performance

Protocol a53c060. First dry run and frozen V2 fits match. At
08:18:58.701 UTC, 120 fixtures, 1,103 offers and 5,036 corner
samples. V6 weight 0 both before and after the filter, so market
probabilities are identical. At 08:19:03.141 UTC, 120 fixtures,
423 offers and 869 shots-on-goal prices. No total-shot training
fixture passed. The verified model withholds that category.

| 079 feature | Parent | Verified |
|---|---:|---:|
| Intercept | -.034014 | -.122235 |
| Shot type | .042435 | -.030559 |
| V6 residual | .078761 | -.016081 |
| Role history | .126274 | .052581 |

Shot type is constant in the verified fit. Its coefficient cannot
identify a cross-statistic difference yet. Zero forecasts at first
readback. Both nested references matched the original model and its
fingerprint. The test only measures the paired market subset and
requires another independent period and an audit before any use.

## 2026-12-22 — First 079 fit with both statistics

50932204722 at 00:13:30.470 UTC. 079 trained on 1,119 shots-on-goal
prices across 528 offers and 149 fixtures plus 18 total-shot prices
across nine offers on two of those fixtures. The 08:13:02 UTC dry run
reproduced the digest of the 07:59:10 cutoff. Zero total-shot forward
forecasts yet. 078 used 6,470 prices on 1,371 offers and 151 fixtures.
As of 08:10 UTC 078 had 954 grades across 20 games, Brier .246913 equal
to market, V6 .251403, zero selections.

The two new fixtures had 18 079 forecasts, five positive prices across
three offers, all five lost. Cumulative 079 in-domain forward grades
27 on three matches. Eight positive prices on four offers, -2.42 units,
ROI -30.25%, six out of six early official CLVs, +2.20% mean from
journal percentages. Brier .239610 vs .225635 V6, .237024 break-even,
.240178 price control. Adjusted p 1. Zero pending and invalid under
the original protocol. Neither model qualified. See the [receipt
failure](v2-backend-verification-status.md) for the stricter 091
check. Only 869 rows on 120 games for 079 and 5,036 on 120 for 078
are corroborated. The two new games remain excluded from verified fits.

## 096 — Venue role and attack versus allowance, 2026-12-21

Before outcome evaluation. Test whether a team's change in production
at the current venue role and disagreement with opponent allowance
contribute beyond general form and Unibet price. Use 081 in-domain
full-time half-lines separately for shots, shots on goal and corners.
Rebuild profiles from 089 plus verified 091 observations only. Never
update old V6 rows or use rebuilt values to qualify a forward score.

At UTC quote day start take the ten most recent released matches by
kickoff per team, both overall and in today's role. Require five in
each role. Estimate each side by averaging own volume and opponent
allowance. Add the two means for a match total. Baseline 083 daily
ridge with price offset, intercept, total indicator, price logit and
overall estimate minus line divided by sqrt(line). Add role estimate
minus overall and absolute disagreement of role attack and opposing
allowance, summed over relevant sides, each scaled by sqrt(line).
Train separately after 50 previously graded matches, equal match
weight. Freeze at score creation. Use unchanged 081 first positive
selection and rejection tests. Report exact later T-10 separately.
Quantify historical coverage on 079 missing total-shot rows by key
before grading. No new promotion rule or live model.

### 096 result — REJECTED

Protocol 4aad1b1. 089 history plus 091 verified counts. Older availability
inferred from file metadata on July 1. Of 693 in-domain 079 total-shot
scores missing role history across 474 offers on 125 fixtures, 609
across 421 offers on 111 fixtures could be rebuilt under the stricter
five-per-role protocol. Includes three old T-1D rows from 16363726
that had yet to reach the training window. No rewritten scores.
Daily cutoff and input population differ from the live adapter.

| Target | Supported / matches | Graded / matches | Brier model / price / control / V6 | Wins / graded picks | ROI [95% interval] | Price-only CLV / early picks |
|---|---:|---:|---:|---:|---:|---:|
| Shots | 1,475 / 260 | 804 / 164 | .254134 / .251133 / .249984 / .266355 | 59 / 133 | -13.66% [-30.43%, +2.98%] | -0.52% on 1 / 132 |
| Shots on goal | 2,416 / 313 | 1,583 / 220 | .253241 / .248833 / .252039 / .252207 | 100 / 217 | -3.82% [-17.66%, +10.44%] | +1.67% on 17 / 238 |
| Corners | 2,443 / 313 | 1,609 / 220 | .250833 / .247103 / .248006 / .252014 | 89 / 199 | -13.35% [-26.61%, -0.01%] | -0.20% on 11 / 211 |

Paired intervals vs the general-form control [-.002362,.010863],
[-.003387,.005992], [-.001996,.007859] respectively. 139, 246, 220
picks before grading. No graded pick had official CLV. All three
lost to the market and to their matched controls.

### Frozen 078/079 training lineage, 2026-12-21

Read-only reproduction of the complete training digest under each
original cutoff. For each match, verify all three 091 counts and
the exact actual used for every side and period against the raw data
fetched with the canonical result. Counts below are matches / rows.
Unsupported means insufficient corroboration for the entire fixture.
A conflict in another statistic can disqualify an otherwise correct row.

| Training set | Total | Verified | Missing receipt | Half sums disagree | Final unconfirmed | Source integrity |
|---|---:|---:|---:|---:|---:|---:|
| 079 21:12:49 UTC | 147 / 1,095 | 120 / 869 | 20 / 172 | 6 / 42 | 1 / 12 | 0 / 0 |
| 078 21:12:36 UTC | 149 / 6,332 | 120 / 5,036 | 21 / 1,006 | 6 / 226 | 1 / 48 | 1 / 16 |

079 contains only shots on goal. Its minimum of 100 distinct matches
is pooled. The first valid total-shot examples can enable that category
with very little support. The new training report counts matches, exact
offers and samples per statistic outside the frozen artifact. No change
to either prospectively registered model, existing grades or gates.

## 095 — Historical production of currently quoted shooters, 2026-12-21

Before outcome evaluation. Does the group of players listed for a
shot prop account for an unusually high or low share of its team's
previous shot production? Two separate match and team targets, shots
and shots on goal. No player wagers or inferred starting lineups.
Use 083 exact raw receipts and its five-player minimum on each side.
Match by normalized full name within the same team only, rejecting
ambiguous names, participant conflicts and duplicate IDs. No approximate
matching or alias learning from future appearances.

Use prior 089 and 091 verified fixtures with complete shot maps that
match both team attempt counts. Require valid expected goals for all
attempts, one distinct player ID per attempt and no conflicting copies.
Use the latest ten eligible matches per team (minimum five) released
before the UTC quote day, 90-day half-life. For each relevant team
require at least three unambiguous linked shooters. Calculate shares of
historical team shots and xG contributed by the currently priced group.
Average both teams for the match market. Control for market logit,
team/total, relative player volume, concentration, listed count and
matched fraction. Add the two shares. No lineup assumption.

083 logistic offset after 50 previously graded matches per target.
Only 091 confirmed outcomes. Apply 081 selection and rejection rules
unchanged. Report T-10 prices separately. Assess coverage before
replay. A small or missing sample cannot qualify a model.

### 095 result — REJECTED

Protocol 14bedb5. `python -u scripts/offline_v2/capture_shooters.py`
then `python scripts/offline_v2/run_shooters.py --coverage-only`
and `python scripts/offline_v2/run_shooters.py`. 9,678 pre-July copies,
527 later maps and 902 price lists projected without names. Of 6,395
verified team-stat fixtures, 3,098 met shotmap checks, 2,804 lacked
maps, 484 incomplete, eight conflicts and one attempt mismatch.
Within-team exact normalized name matches remain proxies for player
identity. Two providers do not share player IDs. No confirmed minutes
or starting lineup. Pre-July availability inferred from historic file
metadata or savedAt, not original feed receipts.

| Target | Linked / matches | Mean matched fraction | Graded / matches | Brier model / price / control / V6 | Wins / graded picks | ROI [95% interval] | Price-only CLV / early picks |
|---|---:|---:|---:|---|---:|---:|---:|
| Shots on goal | 2,394 / 325 | 73.17% | 1,564 / 228 | .256686 / .249777 / .255634 / .255617 | 92 / 190 | +1.90% [-13.04%, +16.98%] | +2.73% on 12 / 203 |
| Shots | 1,207 / 249 | 77.81% | 623 / 151 | .258161 / .252512 / .255083 / .264909 | 45 / 104 | -12.38% [-31.57%, +7.14%] | +3.36% on 6 / 111 |

Paired intervals vs the control [-.002536,.004651] and
[-.001638,.007975]. 209 and 114 picks before grading. No graded
pick had official CLV. Neither improved over price or control.

## 094 — Recover team corner tails from totals and handicaps, 2026-12-21

Before outcome evaluation. One full-time team corner candidate, home
and away jointly. Construct a distribution over pairs of corner counts
from the 089 archive before July 1. Include 0 to 30 corners per team
and 1% independent Poisson smoothing at historical mean counts. Fit
to simultaneous two-sided total half-lines and three-way integer
corner handicaps, removing each market's margin proportionally.
Require at least three complete totals and three distinct handicaps
from one verified pre-match Kambi receipt. Home wins at difference
strictly greater than minus the quoted home adjustment. Draw mass
is the difference between adjacent tail probabilities. Use both
tails per handicap. Check orientation and quote timing.

Minimize KL divergence to the historical prior plus squared tail
probability errors divided by twice 0.02 squared. No team corner
prices enter this reconstruction. Compare with the identical
reconstruction using totals alone. Add the joint versus total-only
team tail logit difference to a rolling 083 price-offset regression
with home indicator, market logit and total-only logit deviation.
Use exact in-domain 081 team prices and only 091 verified releases,
50 earlier fixtures to start. Earliest positive EV across both sides
per match, 081 rejection requirements, report price-only official CLV
independently. No tuning or new policy based on inspected returns.

### 094 result — REJECTED

Protocol 7cb6a62. `python -u scripts/offline_v2/capture_corner_distribution.py`
then `python -u scripts/offline_v2/run_corner_distribution.py`. Of 902
receipts, 897 passed source checks, 896 supported reconstruction and
1,784 team prices were linked. The original 5,828 historical pairs lay
within the grid. After warm-up, 1,367 predictions, 1,181 graded over
243 matches. Correlation between reconstructed and quoted team tails
was .9831 vs .3637 with totals alone. The absolute probability errors
against the market averaged .00945 vs .08752. This is reconstruction
of a quote, not verification of true probabilities.

Brier .249873 vs price .247734, control .249889, V6 .252771. Paired
interval vs control [-.000234,+.000211]. 169 selections, 162 graded,
68 wins, -28.32 units, ROI -17.48% (95% interval -32.43% to -2.38%).
Zero official comparisons among 164 early prices. The reconstructed
probability adds little independent information. No deployment.

## 093 — Historical pressure by half for corner pricing, 2026-12-21

Before outcome evaluation. The 082 simultaneous quote universe contains
2,474 observations per half across 329 matches before calibration.
All 1,701 period counts for 567 fixtures admitted by 091 match the
same raw receipt. Test two distinct hypotheses, one for each half.
Can the past pressure in that half improve the conditional probability
of a corner over compared with models based only on primary counts?

Train separate paired Poisson tree models for first- and second-half
corners. Same parameters and timing as 092, using only corresponding
half statistics from completed earlier games. Baseline uses corner,
shot and on-target counts, richer model adds blocked attempts, box
shots and clearances. Require complete halves and full-time consistency
for all six fields, the 089 and 091 provenance checks and matching
082 labels. Do not use any event from the current match.

Daily logistic offset with 50 earlier graded fixtures per half, team
vs total indicator, market logit, deviation from historical baseline,
plus change in logit from the pressure model. Use the latest decision
time of the required 082 quotes. Apply 081 selection and rejection
screen separately to both halves. Preserve unresolved selections and
measure exact later official closes independently as in 092. Never
choose a team, threshold or period on inspected returns.

### 093 result — REJECTED

Protocol 17a2bc7. `python scripts/offline_v2/run_half_pressure.py`.
Both halves used 5,772 archive fixtures, 530 confirmed later games
for profile updates and 10,114 training rows. Per half, 2,324 supported
prices, 1,739 after warm-up, 235 not yet graded or not confirmed.

| Half | Graded / matches | Brier model / price / control / V6 | Wins / graded picks | ROI [95% interval] | Price-only CLV / early picks |
|---|---:|---|---:|---:|---:|
| First | 1,504 / 216 | .251731 / .248309 / .250727 / .250813 | 23 / 58 | -25.43% [-48.93%, -1.31%] | -3.51% on 1 / 60 |
| Second | 1,504 / 216 | .248191 / .245149 / .246845 / .249160 | 101 / 190 | -3.75% [-16.89%, +8.62%] | -0.19% on 8 / 199 |

Paired intervals vs the control [-.001370,.003543] and
[-.002433,.005153]. Both worse on mean Brier than price and control.
61 and 207 selections including unresolved. No official close among
the graded picks. No retention, deployment or new approval evidence.

## 092 — Learn attacking pressure from earlier matches, 2026-12-21

Before outcome evaluation. Test nonlinear interactions among blocked
attempts, shots inside the box and clearances as pre-match predictors
for shots, shots on goal and corners. One fixed count model per target.
Train on 089 verified historical fixtures with all three additional
statistics from the pinned June table, exact period sums and plausible
attempt counts. Use two team examples per game with venue and weighted
for/against profiles for both sides. Prior 10 games, minimum five, 90-day
half-life. Only use earlier games ending before the training fixture day
(kickoff plus three hours). All historical examples used for fitting
only after July 1. Archive receipt dates remain approximate.

Fit once on the archive, paired Poisson histogram gradient boosting
models with and without the added fields. Both see histories of all
three targets. 80 rounds, learning rate .05, seven leaves, minimum 60
rows per leaf, L2 penalty five, seed 92, no early stopping. Translate
means into team or aggregate Poisson tails. For later supported 081
prices, refresh team profiles daily only on released 091 results with
the corresponding raw statistics verified. Always retain predictions
on unconfirmed matches, withholding outcomes from fitting and metrics.

Apply the 083 rolling logistic offset after 50 previously graded matches,
team/total, own market logit and baseline tree logit deviation. Add
only the change in logit from the richer trees. Apply the 081 rejection
screen and selection unchanged. No tuning on returns or promotion.

### 092 result — REJECTED

Protocol 3bc24d6. `python -u scripts/offline_v2/capture_pressure.py`
then `python scripts/offline_v2/run_pressure.py`. 567 raw receipts,
566 with supplementary display and numeric confirmation, 530 with
consistent period and attempt checks. 5,772 archive fixtures, 10,114
eligible team training rows. Supplementary June fields are from the
pinned numeric table with period checks. They lack the separate display
audit of the three targets. 6,622 supported prices before calibration,
4,963 forecasts after warm-up, 4,185 graded and 778 unmatched or pending.

| Target | Graded / matches | Brier model / price / control / V6 | Wins / graded picks | ROI [95% interval] | Price-only T-10 CLV / early picks |
|---|---:|---|---:|---:|---:|
| Corners | 1,681 / 228 | .249707 / .247087 / .248528 / .252117 | 90 / 198 | -11.37% [-25.06%, +2.30%] | -1.91% on 8 / 209 |
| Shots on goal | 1,655 / 228 | .251557 / .248878 / .250855 / .252765 | 110 / 226 | +0.05% [-13.19%, +14.48%] | +2.07% on 20 / 253 |
| Shots | 849 / 172 | .250574 / .251654 / .250592 / .266615 | 45 / 96 | -9.47% [-28.55%, +9.90%] | +12.71% on 1 / 98 |

Paired intervals against control [-.001016,.003411], [-.000926,.002389],
[-.003970,.003947]. No reliable improvement. After scoring, separated
the price diagnostic from ROI to avoid losing comparisons when outcomes
are withheld. Official exact-line prices were later than the decisions
and 9.94–9.98 minutes before kickoff. All 29 belong to selections
without an audited result. None qualify as paired ROI and CLV evidence.
On Dec 19–20 UTC kickoffs only, 25 of 25 selections made at least 15
minutes before kickoff had official closes. This is a coverage check,
never a post-hoc performance subset or a reason to retain the model.

## 091 — Verify V2 outcome releases, 2026-12-21

Before any dependent training. Audit 081 historical V2 outcomes against
raw statistics and results on the exact canonical receipt, plus full-time
incidents when available. Require verified raw hashes and fixture IDs,
consistent team, kickoff, score and release, and either a final regulation
result or a confirming FT incident with matching score. Reject extra
time, inconsistent active status, partial or conflicting evidence.
Require numeric/display agreement on both teams, half sums and the
attempt constraint for every period. Preserve original grades and record
any exclusions separately. Do not filter out predictions based on future
availability. This is a label audit, not a new selection experiment.

### 091 result — VERIFIED audit, PARTIAL historical evidence

Protocol f1dc02e. `python -u scripts/offline_v2/capture_outcome_evidence.py`
then `python scripts/offline_v2/run_outcome_evidence.py`. Of 630 dated
V2 results, 567 passed all checks across all three markets. All 567
had an FT incident at 90 minutes. These 1,701 count pairs link to 6,153
prices. Another 141 prices had no grade. Keep all input price keys.

| First failing check | Matches | Prices |
|---|---:|---:|
| No identical result receipt time | 25 | 503 |
| Result payload hash mismatch | 21 | 8 |
| Missing final and second half | 1 | 30 |
| Half sums disagree with full time | 16 | 174 |

25 had older observations from all three sources. Never substitute
an earlier fetch for exact confirmation. 21 stored only normalized
scores under event hashes. 16421065 had only HT and 1ST/ALL data.
Across the 16 half discrepancies, 13 on-target pairs, three attempt
pairs and one corner pair differed by one. No inference about the
provider's final ruling. Of the 226 historical shots-on-goal picks in
090, 205 cleared this additional audit. Keep the original result and
its rejection intact. Only audited outcomes may train the next study.

## 090 — Pre-match score paths implied by 1X2 and goal totals, 2026-12-21

Before outcome evaluation. Test whether the expected fraction of time
with a team ahead or behind adds predictive information for the three
full-match statistics. Use no in-play information. Only target markets
are selectable. Require exact raw receipt, match identity, participant
orientation, open prices, no future updates, a unique regular 1X2 and
one main total-goals half-line from the same raw pre-match event.

Remove proportional margin on both auxiliary markets. Infer total
Poisson intensity from the goals tail, then solve for the home share
that reproduces the home-win probability plus half a draw. Reject
infeasible combinations. Integrate the resulting independent Poisson
score difference over 90 equal midpoint intervals. Predictors added:
goal intensity, expected non-level fraction, signed time behind minus
ahead for the selected team (zero for totals). These are proxies for
game state, not observed score paths. No parameter tuning.

Use the 089 verified archive strength input on identical supported keys.
Control for team/total, own market logit, time to kickoff and strength.
Same 083 daily logistic fit after 50 previously graded matches per
statistic. Apply 081 selection, interval and rejection rules unchanged.
No new qualification or deployment on this reused history.

### 090 result — REJECTED

Protocol 552f94d. `python -u scripts/offline_v2/capture_goal_context.py`
then `python scripts/offline_v2/run_goal_context.py`. Of 902 raw receipts
across 347 matches, 897 passed identity, clock and price tests. All
897 were feasible. 6,967 aligned prices, 6,574 with strength inputs.
57 pending after warm-up excluded from outcomes.

| Target | Graded / matches | Brier model / price / control / V6 | Wins / picks | ROI [95% interval] | Official CLV |
|---|---:|---|---:|---:|---:|
| Corners | 1,932 / 260 | .249693 / .247537 / .249202 / .251819 | 111 / 238 | -10.37% [-22.91%, +1.73%] | 14 at -0.46% |
| Shots on goal | 1,906 / 260 | .251870 / .249038 / .250762 / .253665 | 115 / 226 | +4.62% [-8.72%, +18.54%] | 9 at +2.29% |
| Shots | 1,038 / 196 | .254829 / .251570 / .251970 / .266471 | 41 / 95 | -15.93% [-35.15%, +3.66%] | 0 |

Paired intervals against control, in table order: [-.004957,.005755],
[-.004204,.006550], [-.001486,.007870]. The model lost on Brier to
price and control in all three cases. Of selections at least 15 minutes
early, 14/231, 9/222 and 0/93 had usable official CLV. No deployment.

Settlement provenance check: exact-ID archive rows with a pre-match
snapshot and authoritative team statistics, all three targets. Compared
94,251 legacy corner grades, 11,318 on-target grades and 11,800 shot
grades. 12, 11 and 15 mismatches all occurred on 13472606. Legacy
full-match home/away counts were exactly the first-half pairs (2/2,
3/2 and 6/6). Verified full-time pairs are 3/4, 8/5 and 16/14.
Legacy calculations are not independent sportsbook grades. The Opta
support job concerns rankings, not an outcome feed.

## 089 — Source reconciliation and 080 sensitivity, 2026-12-21

Before replay. Reconstruct the 080 archive universe by exact fixture,
team IDs and kickoff using local raw files available before July 1.
For each market require a complete numeric and display agreement in
at least one copy for every team and period, including duplicate groups.
Require all copies' display counts to agree. Check both half sums and
on-target <= attempts again. Reject ambiguous identities, extra time
and incomplete evidence. Never correct a value by guessing from text
alone. Audit differences from the frozen archive, including previously
undetected ones. Preserve the original.

On changed input only, refit 080 with identical V2 cutoff, labels,
settings and screening criterion. Report overall and individual
statistics as sensitivity diagnostics only. Repeated positive prices
remain correlated. This reuses inspected outcomes and cannot qualify
a model for deployment.

### 089 source inventory before replay

The frozen table also contains Mongo-only fixtures. Verify the app
teamstats reference read-only, restricting it to previously archived
fixtures and records saved before July 1. Require Mongo-only values
to match the pinned June archive exactly. A later read can corroborate
or exclude an old count, never introduce a new count for these games.
Apply the same copy checks. Capture no personal or betting information.

### 089 result — VERIFIED source audit, REJECTED model

Protocols 43bc8df, 3ef515a. Reproduce with
`python -u scripts/offline_v2/capture_archive_counts.py` for a new
capture or `python scripts/offline_v2/run_reconciled_strength.py --capture-sha256 61301da6442b76e3c658203f1df78a73c76f71251b2b64a4a931bd35c3b14394` for the pinned one. Verified counts digest
d4d2d763c3c494225278bef63a12502b68f5117a5dc678bd040516aefabdea64.
Source availability is based on historical file dates and savedAt.
It cannot establish independent contemporaneous collection.

9,565 local and 6,688 read-only Mongo copies. Of 6,093 archive fixtures,
5,828 passed (1,350 Mongo-only), including four recovered from 088's
quarantine. Removed 196 more than the period checks alone identified
among previously accepted matches. Overall exclusions: 229 identity
or timestamp issues including absent IDs, 28 impossible or inconsistent
counts, six lacking numeric corroboration, two conflicting display
copies. No previously valid and retained counts changed. Example
12468444 also had a 90-minute kickoff conflict and remains excluded.

| Target | Graded prices / fixtures | Brier refit / price / control / V6 | Positive prices / markets / matches | Virtual return per price |
|---|---:|---|---:|---:|
| Corners | 1,941 / 261 | .246968 / .247469 / .247122 / .251951 | 4 / 1 / 1 | -100% |
| Shots on goal | 1,915 / 261 | .250131 / .249021 / .251234 / .253335 | 1,696 / 814 / 256 | -0.81% |
| Shots | 1,152 / 225 | .248285 / .250737 / .249177 / .270095 | 97 / 79 / 65 | -20.57% |
| Overall | 5,008 / 261 | .248309 / .248577 / .248964 / .256171 | 1,797 / 894 / 256 | -2.09% |

Paired overall Brier intervals vs price [-.002283,.001744], calibration
[-.001736,.000441], V6 [-.013457,-.002349]. Projected EV +8.06%
failed to transfer to actual outcomes. No qualifying statistical edge.
No new CLV or forward claim. The legacy 080 estimates remain archived.

## 088 — Conditional shot accuracy across two simultaneous prices, 2026-12-21

Before outcome evaluation. Test whether historical finishing accuracy
adds information to a pair of quoted shot markets. Separate full-time
targets for shots and shots on goal. Require exactly one verified 081/080
anchor for each statistic from the same raw event, scope and timestamp.
Use the later of their creation times. Exclude ambiguous pairs.

Join both counts by exact fixture, kickoff and teams, including all
verified archive seasons. Prior UTC days only, both outcomes released.
Require five matches per team. Weight by 180-day half-life. Form a beta
distribution with a 100-attempt prior at the pooled accuracy rate.
Add half the attacking team's on/off-target counts and half its opponent's
conceded counts. For totals pool both attacks before adding the prior.
Use 32 midpoint beta quantiles to translate the companion price into
a Poisson tail for the target line. Multiply the market-implied attempt
rate by accuracy for shots on goal, divide the on-target rate by accuracy
for shots. Both quoted probabilities are one-sided break-even proxies.

Use the 083 rolling logistic model after 50 previously graded matches.
Control with team/total, own market logit, 080 signal and log ratio of
market-implied on-target to total rates. Add only the logit difference
between translated and quoted probabilities. Apply 081 selection,
bootstrap and rejection rules unchanged, including comparison against
price and V6. No parameter tuning, deployment or relaxed approval gates.

### 088 input correction before fitting

The initial count validator halted on seven impossible full-time shot
pairs. Across the 6,093 archived fixtures actually used by 080, 73 had
contradictory period totals in one or more primary markets. All 16
fixtures with impossible on-target counts in any period are among them.
Quarantine entire affected archived fixtures across all three markets,
including the strength feature. Refit the unchanged 080 Poisson rates
on the remaining history at each forecast date. Keep the 080 quote
universe unchanged, including all earlier domain and availability checks.
Do not overwrite historical inputs, outputs or classifications.

### 088 result — REJECTED

Protocol fa7cee7 and input correction de1277f. Reproduce with
`python scripts/offline_v2/run_shot_accuracy.py`. In the pinned long
table the label Total shots uses totalShotsOnGoal, renamed totalShots
in V2. Shots on target uses shotsOnGoal throughout. The archive had
37,046 rows for each of the two source names, zero for totalShots.
Each V2 input had 630 full-time results per canonical key.

Among the 73 removed matches, discrepancies between halves and full
time affected 46 shot counts, 63 on-target counts and 43 corner counts,
with overlap. Example 12468444, a local away file's numeric counts for
attempts were 2/18, compared with display strings 18/10. The home file
gave 18/10 for both fields. This is a source consistency failure.
080's historical estimates and subsequent reuse of its features should
be treated as affected pending source reconciliation.

6,020 remaining archive matches plus 630 dated V2 results. 1,528 exact
price pairs before warm-up. 15 pending predictions per target excluded.

| Target | Graded / matches | Brier model / price / control / V6 | Wins / picks | ROI [95% interval] | Official CLV |
|---|---:|---|---:|---:|---:|
| Shots on goal | 1,038 / 196 | .259282 / .248718 / .256544 / .251612 | 87 / 175 | +3.98% [-11.51%, +19.35%] | 12 at +2.16% |
| Total shots | 1,038 / 196 | .251118 / .251570 / .250513 / .266471 | 35 / 83 | -18.78% [-39.13%, +1.96%] | 3 at +3.67% |

Paired Brier intervals versus the control were [-.000615, .006319]
and [-.001006, .002371]. Neither beat the control. 12 of 169 and
3 of 81 picks made with at least 15 minutes left had official CLV.
No prospective promotion.

## 087 — Forecast the next price on a fixed line, 2026-12-21

Before outcome evaluation. Predict the change in quoted probability on
the next distinct capture of the exact 085 offer, event and kickoff.
Corner prices use both sides. Shots use the one-sided break-even proxy.
Never use an intermediate quote as official CLV. All full-time curves
with at least 15 minutes left at decision qualify for forecasting after
warm-up. Keep forecasts for lines that never return in outcome scoring
and virtual selections. Only the movement label requires another quote
after the decision and before kickoff. A return may occur inside T-15.

Separate daily ridge per statistic, penalty one, equal fixture weights,
training standardization, at least 30 prior fixtures at kickoff before
UTC day start. Use logit price, team/total, time left, prior exact-line
availability, elapsed time, last price change, deviation from simultaneous
median implied count and interactions with time left. Predict a probability
delta. Clip shifted price to [.001,.999] and enforce descending tails by
isotonic projection within each capture. Compare paired fixture MSE with
no change. For outcomes, apply one common market calibration to shifted
and original prices (085 archive plus strictly earlier grades, logistic
offset, team/total intercepts and logit slope, unit ridge). No coefficient
or threshold search on returns. First positive EV per match and statistic,
highest EV then key for simultaneous prices. Use 085 rejection rules plus
at least 150 fixtures with later quotes and a below-zero upper limit for
paired MSE change (10,000 fixture bootstrap draws, three-way correction).
Historical screening only. No change to production or approval gates.

### 087 result — REJECTED

Protocol af334f5. Run `python scripts/offline_v2/run_next_quote.py`.
Inputs pinned in code, including 085 parquet 8abcaa0a…c4a56e8a. No 085
fitted outputs used. Paired movement differences, forecast minus static,
are shown in millionths of squared probability.

| Target | Later observations / matches | MSE change [adjusted interval] | Graded / matches | Brier model / price / calibration | Anchor model / V6 | Wins / picks |
|---|---:|---|---:|---|---|---:|
| Corners | 7,802 / 231 | -0.76 [-8.19, 6.58] | 12,831 / 300 | .201075 / .201398 / .201130 | .248117 / .252863 | 17 / 38 |
| Shots on goal | 5,032 / 231 | -15.99 [-51.10, 16.53] | 8,707 / 300 | .223935 / .220548 / .224340 | .253349 / .253166 | 1 / 1 |
| Total shots | 1,826 / 135 | -37.41 [-125.68, 46.47] | 4,339 / 242 | .244985 / .240859 / .244886 | .253776 / .276529 | 1 / 1 |

No reliable movement gain. Shots on goal improved over calibration
(paired interval -0.000784 to -0.000028), but lost to price and V6.
Corners lost 9.45 units (-24.87%, 95% interval -51.26% to +2.82%).
26 of the 38 selected lines had no further qualifying observation.
The single shot returns (+0.29 and +0.54 units) cannot establish ROI.
Zero official closes for these picks. No model retained.

## 086 — Score-state adjustment of historical shots, 2026-12-21

Before outcome evaluation. Test whether historical team volume is
distorted by time spent leading or trailing. Two separate models for
full-match shots and shots on target. Same supported 081 prices and
080 prior team strength. No information from the target match beyond
the pre-kickoff quote and fixture. Require the prior match's identity,
two verified shot totals, consistent goal progression, regulation final
and known availability. Omit dismissals, extra time and ambiguous goal
ordering. A goal shot belongs to the prior state. First-half added
time goals determine the second-half opening score. Exclude added-time
shots and seconds from all rate numerators and denominators.

Construct regular-time shot rates by team both for and against. Use
all attempts for both targets to avoid imposing a provider-specific
on-target convention. Weight by 180-day half-life, shrink toward the
overall state rate with five game equivalents and require five previous
complete fixtures per team. Model inputs combine own attacking rates
with opponent concessions in the same game state. Test two contrasts:
tied minus all, trailing minus leading. Aggregate both sides for totals.
Control includes unconditional rates, pre-price 080 shift, team vs total
indicator and market logit. Same 083 daily weighted ridge calibration,
50 earlier matches, and 081 rejection requirements. No optimizing by
state, threshold, minute, or team on this history. All production
approval requirements remain unchanged.

### 086 result — REJECTED

Protocol a7f15e3. Local full match JSON (both plain and wrapped event
arrays) supplied 3,713 records. V2 supplied 856 records with raw shots
and incidents at exactly the canonical result receipt. Excluded 39
result rows with no reliable kickoff or premature receipt before the
join. No player names used. Across 2,430 unique match IDs, 1,754
distinct fixtures passed linkage, regulation clock and score checks.
Discarded record counts, not match counts: 1,542 duplicates, 865
dismissals, 294 own goals, 105 progression conflicts, 4 tied goal
timestamps, 3 unsupported period records, 2 unlinked identities.
Local history is used only from July 1 onward. As in 080 the local
archive age is inferred from file metadata, not original feed receipts.

| Target | Graded / matches | Brier 086 / price / control / V6 | Wins / picks | ROI (95% interval) | Official CLV |
|---|---:|---|---:|---:|---:|
| Shots on goal | 1,867 / 255 | .253494 / .248597 / .250355 / .253185 | 117 / 245 | -1.93% [-14.84%, +11.10%] | 15 at -0.82% |
| Total shots | 1,017 / 192 | .252236 / .251139 / .251246 / .267259 | 34 / 77 | -14.82% [-35.69%, +6.86%] | 0 |

Paired intervals vs the same historical rates without score-state
contrasts: [-.000305, +.006417] and [-.001771, +.003898].
Neither improved against the control or book. No price policy change.
21 and 15 ungraded observations were excluded from performance.
Rebuild with `python scripts/offline_v2/capture_score_states.py`
or use the pinned input with `python scripts/offline_v2/run_score_states.py --event-sha256 d4aaf7c74bfea002c497970afae8e39baab4766e2d84c34edae930abe6f52de3`.

Additional input audit on 085 full-time receipts, by exact offer key
with at least two distinct pre-match observations: 5,002 corner lines
across 266 fixtures, 3,473 shots-on-target lines across 266 fixtures,
1,833 total-shot lines across 171 fixtures. Over prices changed from
first to last on 3,974, 2,970 and 1,646 lines respectively. Only 22,
22 and 21 fixtures reached the last 15 minutes. A later observation
is a research label, not a substitute for official T-10 CLV.

## 085 — Ordered market distributions, 2026-12-21

Three fixed full-time models for shots, shots on goal and corners. Can
the allocation of probability across possible count ranges be learned
better by scoring the one observed range than by fitting separate line
labels? Unlike 073, predict every offered half-line, not only the
balanced one. Require two or more distinct simultaneous thresholds
aligned with an eligible 081 anchor and its 083 receipt hash. No V6
extrapolation. Full-time home, away and match totals. Use both sides
for corners, over only for shots. Reject price inversions. Remove
proportional margin when both sides are present.

Construct a probability mass per interval between consecutive lines,
including the two outside tails. Blend in 5% Poisson probabilities
at the median implied rate to handle rounded flat quotes. Fit a
normalized exponential tilt by minimizing log loss of the observed
interval. Three fixed features: signed market CDF midpoint scaled to
[-1,1], its square, and signed midpoint times match-total indicator.
Control is price-only logistic calibration with market logit offset,
team and total intercepts and price slope. Both use unit ridge and
equal match weights, equal ladders per match and equal thresholds
within ladder for control. Seed with the 081 pre-July price archive
using all aligned lines, refit daily on available grades only.

Use the 081 rejection requirements for each stat, including the
Bonferroni-adjusted paired bound versus control, match-weighted Brier
versus price and a separate matched V6 comparison on exact anchor
lines. Evaluate one earliest positive opportunity per match and stat.
No search by line, odds or threshold. Require prospective verification
under existing gates before any promotion.

### 085 result — REJECTED for all three targets

Protocol d1dfa64. Read-only capture returned 35,335 rows, of which
718 corner quotes lacked an under price. Of 34,617 remaining prices
34,383 linked to accepted 083 receipts and 33,942 survived curve
completeness and monotonicity checks. Seed 39,770 aligned archive
prices, each curve weighted once within a match. 730 ungraded prices.
The estimated curves were monotone across all offered thresholds.

| Target | Graded lines / curves / matches | Brier 085 / price / control | Matched 085 / V6 (lines) |
|---|---:|---|---|
| Corners | 16,388 / 2,621 / 341 | .199571 / .200256 / .199528 | .247860 / .252349 (2,622) |
| Shots on goal | 10,988 / 2,566 / 341 | .222405 / .219358 / .222336 | .253331 / .253183 (2,568) |
| Total shots | 5,836 / 1,541 / 284 | .245239 / .242478 / .244915 | .254447 / .274639 (1,543) |

Paired intervals vs the line-level control: corners [-.000133, +.000222],
shots on goal [-.000008, +.000148], shots [+.000039, +.000596].
Only corners produced positive estimated EV, 19 distinct picks, all
alternate lines, 10 wins, -4.14 units, -21.79% ROI (95% interval
-53.68% to +10.47%), one official comparison at zero CLV. The other
two have no ROI or CLV estimate. More lines do not add matches.
No retuning or promotion.

Commands: `python scripts/offline_v2/capture_ladders.py` and
`python scripts/offline_v2/run_ordinal.py --ladder-sha256 426fd085a7c69e5118169e5a99e9e6d350a2fec30f3f6f42a55a775bf9477bf5`.
Uses the pinned local inputs for 081 and 083. Rechecked V1 authoritative
grades against the 66,376 comparable legacy full-time primary rows with
prematch snapshots. All 34 settlement disagreements were on 13472606,
Vasco da Gama vs Internacional, already excluded from the test leagues.
Agreement between archives does not verify official Unibet settlements.

## 084 — Three-way dominance versus team count prices, 2026-12-21

Two independent full-time models. Test whether the over/under odds
for one team understate its strength relative to the opposing side as
priced in Most Corners or Most Shots on Target. Never bet on the
three-way market. Both team prices, match total and the three-way
offer must have the same valid 083 receipt. Both sides of the
individual corner line, only overs on shots on goal. Use 081 balanced
line selection. Exclude ambiguous participant IDs and missing teams.

Remove proportional margin on the three-way market. Compute the
probability of winning plus half the draw. Compare with the Skellam
benchmark using the two team implied Poisson rates rescaled to sum
to the implied full-match rate. The signed difference on the logit
scale is the sole new feature, reversed for away. The control uses
price offset, intercept, home indicator, price slope, cached 080
strength shift and 081 team/total discrepancy. Use the same daily
unit-ridge estimation and earlier 50-match warmup as 083.

Apply the 081 rejection screen unchanged including one earliest positive
decision per match per stat, three-comparison paired interval and all
three references. Existing forward approval requirements remain in
force. Historical test only, no tuning by league, side or horizon.

### 084 results — REJECTED

Protocol eed2224. Input: frozen 083 capture, 081 in-domain V6 scores
and 080 pre-price history. 15 excluded raw receipt rows for each
market. 2,683 aligned corner prices, 1,777 aligned shots-on-goal
prices, 879 shots-on-goal rows lacked the corresponding 3-way market.
After balancing and requiring history, 1,676 corner and 1,108 shots-
on-goal team prices. Day-by-day calibration required 50 earlier graded
matches. 14 pending prices per target, excluded from Brier and returns.

| Target | Graded / matches | Brier 084 / price / control / V6 | Wins / picks | ROI (95% interval) | Official CLV |
|---|---:|---|---:|---:|---:|
| Corners | 1,276 / 256 | .251727 / .248425 / .251087 / .253020 | 94 / 203 | -11.07% [-24.36%, +2.19%] | 16 at +0.72% |
| Shots on goal | 778 / 215 | .257483 / .246874 / .255366 / .249570 | 80 / 182 | -9.69% [-24.66%, +5.58%] | 15 at +0.90% |

Paired intervals vs the same model without dominance were
[-.000594, +.001940] and [-.001190, +.005703]. Neither improved Brier
against the price or control. Closing coverage on all graded picks was
7.88% and 8.24%. The small matched samples cannot rescue either model.
No prospective activation. Reproduce with
`python scripts/offline_v2/run_dominance.py --capture-sha256 8ce4de6d251d6c0466b6528c55eeb9f11f1f62efb93f5b3be71511ad551e2760`.

New input inventory, without scoring: on the exact in-domain 081
match, stat, scope and quote time, identified 14,239 additional
full-time half-line corner snapshots, 8,918 for shots on target and
4,451 for shots. Zero duplicate snapshot keys. Alternate lines do
not add independent matches. V6 probabilities on the balanced line
must never be treated as direct predictions for other lines.

## 083 — Player price information in team shot totals, 2026-12-21

Two prespecified candidates, one for shots, one for shots on target.
Evaluate full-time team and match overs. No player bets. Question:
does contemporaneous player pricing add information beyond historical
opponent-adjusted strength and the team line itself? Use only 081
prices with an exact market snapshot, matching stored raw hash, event,
kickoff, home/away participant IDs, both team names and timestamps.
Exclude receipts with any unavailable or later change time among the
four collected criteria. No lineup assumption. Ignore suspended offers.
Require five distinct priced players on each side for the same stat.

Choose the line closest to 50% implied per player, lower line for ties.
Invert the over tail to a Poisson proxy. Sum the five largest player
proxies per side. For the match total use both groups. Fit each target
independently, offset at logit break-even. Control has intercepts for
team vs total, logit price slope and the pre-price team strength shift
cached in 080. Candidate adds log top-five volume relative to quoted
team/total volume, concentration (largest share, average of the two
for totals), and a volume interaction for the last 75 minutes.
Standardize numeric features on prior history with equal match weights.
Unit ridge, daily refits after at least 50 distinct graded matches.
No training on a result until the UTC day after its availability.

Apply the 081 rejection screen unchanged including conservative
three-test adjustment, full-price and V6 benchmarks and one earliest
positive EV exposure per match and stat. All existing forward gates
remain mandatory. Test against the aligned no-player control. No search
over player counts, windows or thresholds on these outcomes.

### 083 results — REJECTED

Protocol 925f947. Read-only capture tied 7,009 snapshots to 902
match/time pairs in 081. All 902 event IDs and start times agreed.
Five receipts contained 206 later changes among the four criteria,
up to 14.794 seconds after the recorded receipt. Excluded these
receipts in full. Compared stored payload hashes between the snapshot
and raw record, without recomputing the original hash from a projection.
133 initially unmatched shot prices were resolved by building the
existing alias map with fixture names (e.g. AC Milan and Milan).
Zero unresolved alignment mismatches on remaining shot prices.

| Target | Eligible | Bad receipt | Player coverage exclusions | Linked | With prior strength | Graded / test matches |
|---|---:|---:|---:|---:|---:|---:|
| Shots on goal | 2,671 | 15 | 36 | 2,620 | 2,470 | 1,870 / 259 |
| Total shots | 1,640 | 12 | 351 | 1,277 | 1,190 | 774 / 162 |

21 and 12 predictions respectively still lacked grades at cutoff.
Only pre-price signal and timing columns from 080 were used alongside
the join key. Labels came independently from the audited 081 extract.

| Target | Brier 083 / odds / no-player / V6 | Wins / picks | ROI (95% interval) | Official CLV |
|---|---|---:|---:|---:|
| Shots on goal | .250951 / .249081 / .250023 / .253897 | 123 / 241 | +5.79% [-7.54%, +18.72%] | 9 at -0.17% |
| Total shots | .252743 / .251116 / .251189 / .260785 | 39 / 98 | -20.54% [-39.19%, -0.86%] | 1 at 0.00% |

Paired intervals against the control were [-.002406, +.004099] and
[-.007077, +.010737]. Neither candidate beat the no-player comparison
or the quoted price. The positive historical ROI is not evidence of
prospective value. No subgroup, threshold or policy change.

Commands: `python scripts/offline_v2/capture_player_prices.py` projects
the linked raw documents in 11 resumable batches using the local 081
input. `python scripts/offline_v2/run_player_signal.py --capture-sha256 8ce4de6d251d6c0466b6528c55eeb9f11f1f62efb93f5b3be71511ad551e2760`
replays the local capture with the pinned 080 feature file. A fresh
capture may have a different hash. Individual player prices are
features only, not evidence that a player started or played.

Additional input audit before any comparison-market modeling:
897 valid complete Most Corners offers across 346 matches, and 595
Most Shots on Target offers across 312 matches. Required open 1/X/2
prices, matching home and away IDs, and no late changes. This measures
availability, not returns.

## 082 — Timing of corners conditional on match volume, 2026-12-21

Question registered before scoring. Given simultaneous Unibet team
and total prices, does a team's historical tendency to win or concede
corners in the first half change the probability of a half-time over?
Single pooled candidate for 1ST and 2ND, home, away and total. Require
both half prices and the full-match price for the same scope and time,
plus full-time team prices to weight the total. Balance as in 081.
Exclude conflicts when the two halves do not sum to team totals.

Daily ridge binomial regression of first-half counts conditional on
full-match counts, two venue intercepts, shared attack and opponent
effects, 180-day decay and ridge 12 on team coefficients. June archive
seed, earlier V2 actuals only after fetch and kickoff plus three hours.
Require at least five previous games per team. Use full-time implied
Poisson volume times fitted first or second half share to predict each
half. Compare against identical venue-only shares. For both, learn a
nonnegative weight toward the projected tail on the logit scale from
30 or more prior graded matches, unit ridge, equal match weights, no
additional intercepts. No recalibration on test outcomes before release.

Apply the 081 rejection screen unchanged including one earliest positive
selection per match across both halves, tie by highest EV then score key.
Require lower pooled Brier than price, V6 and venue-only control with
negative upper paired bound versus control. No searches over halves,
teams or thresholds. The existing stricter forward approval requirements
remain mandatory for any eventual candidate.

### 082 result — REJECTED

Protocol a096d6a. Of 6,171 archived fixtures with corner statistics,
48 had a discrepancy between halves and full time for at least one
team. After the archive identity and extra-time exclusions, 43 of
6,093 failed this check. Seed 6,050. Excluded one incomplete and one
inconsistent V2 result from 630 available. Never delete a forecast
because its later result is invalid.

20:10 UTC input, 10,741 V6 over scores audited with zero errors.
Excluded 2,849 outside domain and 27 fixture mismatches. From 7,865
full and half quotes, 3,502 half-time prices qualified after aligning
timestamps, team coverage and calibration warm-up. 3,426 graded on
242 matches, 76 ungraded. Per half, 562 home, 562 away and 589 total
graded. All prices occurred in matched pairs, 51 UTC pricing days.

Match-weighted Brier 0.246298 vs market 0.246291, venue-only control
0.246367, frozen V6 0.249656. The paired interval against control was
[-0.000274, +0.000135]. The fitted weight ranged from 0 to 0.05177.
Best estimated EV across both sides was -6.05%, mean two-sided
overround 10.18%. Zero positive prices, no virtual ROI or CLV.
No evidence that a team-specific split overcomes the price margin.

Reproduce using `python scripts/offline_v2/run_half_corners.py --reuse-sha256 f52fc12426fbc5d7a317c011e7b57f0ecabac5693710671efee89f2a2fe2abbb`.
No model promotion, no half or team selected from the observed outcomes.

### Other input availability, no outcome test

Systematic sample of every fifteenth sorted match ID in 081, 24 matches.
All 66 unique match and timestamp pairs matched a Kambi event capture
with matching event ID and NOT_STARTED state. At least one open player
shot-on-target offer linked by participant IDs in 66/66, total player
shots in 37/66. Most shots on target present in 42/66, most corners
in 66/66. This says nothing about either side's roster completeness,
lineup status, participant orientation, or predictive value. Before
modeling, verify the raw payload hash, event, time and both team IDs
for each target quote. Never grade player props as team markets.

## 081 — Home, away and match total coherence, 2026-12-21

Separate fixed research models for total shots, shots on goal and
corners. No features from other statistics or markets. Hypothesis:
each count total equals the sum of the two team counts. An inconsistency
in three simultaneous implied means may predict overpricing beyond an
own-price model. Different from 073's same-team alternate lines and
080's historical team ratings. This is a new feature test, not a split
or optimization of 080 results. The later data are already inspected.

Restrict to full-time, positive half-lines, three scopes priced at the
same time. Use one balanced line per scope, minimum distance to 0.5
implied probability, lower line breaks ties. Use both sides for corners,
only overs for the two shot stats. Use de-vigged probability when both
sides exist, break-even otherwise. Convert each to an implied Poisson
mean. Predictor is (other two scopes' implied count for this scope
minus its own mean) divided by sqrt(own mean). Fit a nonnegative shared
slope across scopes per stat, logistic price offset, scope intercepts
and price slope. Unit ridge, equal match weights. Control omits only
the discrepancy. Learn on aligned pre-July archive prices and update
daily with only earlier released V2 grades. Compare on supported frozen
V6 quotes with the price proxy, control and V6.

One virtual unit per stat and match at the first positive EV checkpoint,
highest EV breaks simultaneous choices. No retrospective best price.
Require at least 150 evaluated matches per stat, lower match-weighted
Brier than all references, upper paired bootstrap bound below zero
against control (three-test Bonferroni, two-sided family 95%), at least
100 selections with positive lower 95% match ROI bound. Report official
strictly later close comparisons separately. No switching strategies or
activating any result without independent forward review.

### 081 results — REJECTED for all three statistics

Protocol d5a9f3e. June archive hash pinned, 2,619 complete simultaneous
training triples after de-duplication, supported leagues only. Checked
home plus away equals total. Read-only V2 snapshot at 20:10 UTC.
9,752 V6 overs passed the fingerprint and timing audit. 2,722 outside
the domain and 21 without matching current fixture and kickoff excluded.
7,009 eligible prices, 6,966 in complete balanced triples, 6,825 graded.
141 ungraded rows excluded from losses and profits. Daily refit used the
latest available grade strictly before 00:00 UTC, or the pre-July seed.

| Stat | Seed matches | Graded prices / matches | Brier 081 / price / control / V6 | Settled picks | ROI | Official CLV |
|---|---:|---:|---|---:|---:|---|
| Total shots | 818 | 1,599 / 285 | .253066 / .250722 / .253089 / .272155 | 0 | n/a | n/a |
| Shots on goal | 858 | 2,598 / 338 | .251584 / .248659 / .252137 / .253179 | 3 | +112.33% | 3 at -0.64% |
| Corners | 943 | 2,628 / 338 | .248502 / .248404 / .248403 / .252829 | 140 | -10.85% | 6 at -0.46% |

Paired Brier difference intervals vs control, 10,000 match draws,
seed 81, family 95%: total shots [-.000189, +.000144], shots on
goal [-.001850, +.000032], corners [-.000043, +.000241]. All cross
zero and all three models lost to the quoted probability proxy.
Corner ROI interval [-27.12%, +6.37%]. Three wins on shots on goal
cannot estimate downside risk and fall well below the sample gate.
The historical screen is only for rejection. The independent forward
requirements in the readiness checklist remain unchanged.

Reproduce locally with
`python scripts/offline_v2/run_price_coherence.py --reuse-sha256 d0188ab6fb435e930e9a2d02347c22456420f0c07fefddc67b30b0fe20b19d0c`.
Omit the flag for a fresh read of a database that may have changed.
No new policy, production score, or model artifact.

Period coverage among the 347 V2 fixture IDs with supported full-time
quotes: 12,228 first-half and 10,072 second-half corner snapshots.
All three scopes occur in 343 and 323 fixtures respectively, which
does not imply simultaneous availability. Zero team or match half-time
shot snapshots. The two Dec 21 T-10 payloads include first-half player
props and full-time most-shots-on-target prices. Individual player
events cannot be graded as team counts. Assess coverage and timestamps
of these additional prices before proposing a new feature.

## 080 — Multi-season team strength, 2026-12-21

Protocol before replay. Research only. No change to a frozen model,
policy, grading or live selection. Question: does a joint attack and
opponent defence estimate learned from earlier counts improve the
probability of full-time half-line overs beyond an odds-only calibration?
Use one pooled protocol for corners (two-sided fair price) and shots
on goal and total shots (one-sided break-even). Restrict to supported
V6 scores with exact teams, >0 lines, at least five previous games per
team, complete count pairs and valid pre-kickoff timestamps.

Use the June 2026 local archive only after July 1. Its file times are
provenance evidence, not proof of each statistic's original arrival.
Do not replay November-May. Add V2 finals only when both fetch and
kickoff + 3h precede the UTC day of pricing. Fit daily Poisson log rates
by stat with home/away intercepts, shared attack and defence ratings,
180-day half-life, ridge equivalent to eight games per team. Learn a
nonnegative weight for the Poisson tail minus market signal on the
logit scale with a market offset, per-stat intercept and ridge. Compare
with intercepts alone, raw price and frozen V6. Use only previously
available grades, equal match weights, minimum 30 earlier matches per
stat. No tuning on this replay.

Primary screen: at least 150 distinct test matches pooled, lower
match-averaged Brier than each comparator and upper 95% paired match
bootstrap bound below zero against the calibrated price control.
Report virtual flat-unit ROI for positive EV at posted odds only as a
diagnostic. No threshold search or post-hoc subgroup selection.
Even a pass requires a new prospective test. Outcomes already inspected.

### 080 result — REJECTED

Protocol commit `ce7992b`. Local input hashes are pinned in
`scripts/offline_v2/strength_data.py`. The two June 21 archive files
yielded 6,093 match IDs (18,279 complete pairs) after requiring matching
kickoff, distinct team IDs, match statistics and no extra time. The
June file timestamps are local provenance only. Of the 6,324 match
records, 2,993 lacked parseable saved_at. No November-May price replay.
The totalShotsOnGoal to totalShots mapping and home/away/total values
agreed on all 13,043 matched full-time shot rows. Corresponding checks
on 44,360 corner and 12,556 shots-on-goal rows also had zero mismatches.

Read-only V2 snapshot through 15:50 UTC, 2026-12-21. 630 later match
IDs available in the extract, 607 available before the final graded
price day. All 9,716 V6 scores passed the existing integrity audit.
Excluded 2,722 outside the training domain and 21 without a matching
current fixture and kickoff. Of 6,973 prices, 6,616 had sufficient team
history, 5,065 passed calibration warm-up and 5,008 had outcomes across
261 matches over 51 UTC pricing days, August 31 to December 21.
The 57 pending prices do not count as losses. Zero duplicate score keys
or training-time violations. Match-weighted pooled Brier, lower is better.

| Forecast | Brier | 95% paired interval for 080 minus comparator |
| --- | ---: | ---: |
| 080 | 0.248283 | — |
| Market proxy | 0.248577 | -0.002318 to +0.001735 |
| Price-only calibration | 0.248964 | -0.001793 to +0.000432 |
| Frozen V6 | 0.256171 | -0.013480 to -0.002377 |

The primary interval crosses zero (10,000 match bootstrap samples,
seed 80). Other intervals are descriptive. Flat virtual stakes on
1,799 positive prices covering 896 markets on 256 matches implied
+8.06% EV but realized -1.99% ROI. No CLV or future profitability
claim. One-sided shot prices include margin. Daily calibration used
a unit ridge and a shared nonnegative coefficient on logit(Poisson
tail) minus logit(price). Keep 080 offline. Do not select subgroups,
change the gate, or re-optimize against this period.

Reproduce the audited local input with
`python scripts/offline_v2/run_team_strength.py --reuse-sha256 6f596e307455f099ad1c51914f7cb064ee2a0f1e010a6eebb030249f8769888a`.
On a clean checkout with the same archive, omit the flag to capture
the current database view at the specified time filter. Later source
corrections can change that view. No private inputs committed.

## Offline V1 coverage audit, 2026-12-21

Read-only DuckDB counts in `data/derived/offline_v1/normalized`.
The 1,397,038 team_stats_long rows cover 6,172 distinct match IDs
(2023-12-10 through 2026-05-31). The 166,816 market_lines rows and
981,400 market_snapshots rows each cover 1,071 distinct match IDs.
The primary-market intersection in source_coverage was measured with

```sql
SELECT count(DISTINCT resolved_teamstats_match_id), count(*),
       count(DISTINCT resolved_teamstats_match_id) FILTER (WHERE has_clv)
FROM read_parquet('data/derived/offline_v1/normalized/source_coverage.parquet')
WHERE is_primary_target AND has_teamstats_match
  AND has_latest_prematch_snapshot AND has_authoritative_teamstats_outcome;
```

Result: 1,038 IDs, 122,322 rows, 23 IDs linked to CLV. Overlapping
counts were 1,038 for corners, 869 for shots on goal and 825 for total
shots. These are coverage counts only. Earlier statistics may support
team estimates after availability checks. Historical CLV links do not
establish official close quality. No new holdout or model fit.

## 079 — One-sided shot prices, 2026-12-20

Dec 21 evening read, fixtures 16363726 and 16462550 at 20:00 UTC.
18 in-domain predictions, six each T-2h, T-30 and T-10. EV reproduced
to 1e-10. Official later exact-line comparisons on all 12 early prices,
six self-comparisons excluded. Five positive EV observations including
one at T-10. Four earlier positives spanning three offers and two
fixtures had +4.49% mean CLV. This is observation-weighted, pre-grade
evidence only. No 079 predictions for total shots.

15:10 UTC Dec 21, 50830405696, first corrected totalShots prices.
For each side, used at most ten preceding matches in the same role
with both shot values present. Required kickoff plus three hours and
actual fetch before the new price. Chelsea vs Aston Villa had 8/10
role histories and means 14.3125 home, 11.575 away, 25.8875 total.
Athletic Club vs Real Betis had 8/8 and 14.8125, 11.6875, 26.5.
All histories had final scores. Each fixture had 15 new total-shot
scores across five registered models. Chelsea's original 15 retained
missing history. No backfill or 079 total-shot prediction made.
Each fixture had three new 079 shots-on-goal predictions. Chelsea
home and total and Athletic home were positive EV in this window.

After archived outcomes arrived on Dec 21, the 12:38 UTC fits used
1,095 scores on 147 matches (079) and 6,332 on 149 (078). Forward
sample counts stayed unchanged at 9 and 846. No back-scoring.
12:45:42 UTC strict policy report, 0/20 qualified. V3 primary 737
settled across 261 matches, -14.48% ROI (95% interval -23.65% to
-5.43%), 33 official CLVs. V6 corners challenger 138 across 97,
-14.04% (-34.00% to +5.94%), three official CLVs.

First postmatch evaluation at 12:23:18 UTC, 50797837291. Nine
graded, zero invalid or pending. Independent Brier reconstruction
matched 079 0.242527, V6 0.239709, raw implied 0.228968 and adjusted
price control 0.234347. The challenger scored worst. Three positive
observations on the same away over 3.5 won with six actual shots on
goal, +2.58 virtual units on 3u observed stake, mean official CLV
-2.4% on the two earlier prices. This is one exposure cluster.
The 12:15:28 fit grew from 1,080 scores on 145 matches to 1,092
on 146 and still covers shots on goal only. No promotion.

078 at 12:23 UTC had 846 graded observations on 18 matches, Brier
0.246733 for both 078 and market against 0.252639 for V6. 6,308
training rows on 147 matches, weight on V6 zero, zero selections.

Official closing capture 07:50:01.043 UTC, model scored by 07:50:18.
Shots-on-goal away/home/total lines and odds matched the second batch,
EV +1.361%, -5.356%, -4.010%. Earlier CLVs were -4.8%, -8.7%,
-10.6% followed by three zeros. All three self comparisons excluded.
All nine observations still pending in the 08:06:56 UTC report.
The model has zero graded selections and zero invalid rows here.

Second batch, 16541569. 07:25:01 UTC prices, 07:25:17 predictions
from the 06:45:34 fit. Away 3.5 at 1.89 (+1.360%), home 5.5 at 1.95
(-5.357%), total 9.5 at 2.08 (-4.011%). Two positive observations
so far, both the same market on one match.

First prospective batch, 2026-12-21, 50714859812. The 02:15:15 UTC fit
preceded the 02:31:48 quotes and 02:33:01 predictions for Macarthur FC
vs Central Coast Mariners, kickoff 08:00 UTC. Three shots-on-goal overs
recomputed from fit weights with probability, price control and EV
agreement within 1e-10. No total-shot quotes in this batch.

| Scope | Line | Price | EV | Shadow units |
|---|---:|---:|---:|---:|
| Away | 3.5 | 1.80 | +1.161% | 1 |
| Home | 5.5 | 1.78 | -5.075% | 0 |
| Total | 9.5 | 1.86 | -3.844% | 0 |

Earlier prices from before the fit were not scored retrospectively.
These are predictions only. No return or CLV inferred.

First hosted postmatch refit, 50696141831 at 23:44:59.199 UTC.
Training increased from 1,062 scores across 143 matches to 1,080 on
145 after the last two Dec 20 outcomes. These results enter training
only. Their quotes predate the first model. No edge established.

Status: UNPROVEN. Prospective shadow protocol locked before fitting.
The live T-2H snapshot for 16285128 had an over price and no under
price for all six shot markets. Its 1/odds is the break-even probability.
With only one side there is no directly observable no-vig market. The
078 two-sided corner learner does not cover this source contract.

Hypothesis: after correcting the quoted break-even probability for
systematic bias, the stored pre-match V6 forecast and team history
improve prospective shot probabilities over a price-only control.
Primary risk: a model can beat the raw implied probability merely by
estimating the margin and still have no profitable signal.

Freeze one pair of ridge logistic fits with offset logit(1/decimal odds).
Control features are intercept and shot type (+1 shots on goal, -1
total shots). Add two features for the challenger: V6 probability
minus break-even probability divided by 0.1 and the difference between
the stored ten-match role expectation and the line divided by sqrt(line).
Clip each added feature to [-2,2]. Require both features. Minimize
the sum of weighted log losses plus half the squared coefficient norm
with penalties 1,4,4,4 respectively. No feature or threshold search.
Use verified in-domain V6 scores, full time over half-lines with no
under quote, from 90 days of already completed and fetched matches.
Weights sum to one per fixture before a 45-day half-life. At least
100 distinct matches required. Persist each fit before using it on a
new snapshot. Never back-score the training data for evidence.

Assess paired future Brier against all three controls: raw break-even,
calibrated price-only and frozen V6. Require improvement over each.
All strictly positive EVs carry a virtual 1u. Require at least 300
graded selections across 150 matches, positive mean official T-10 CLV
with >=80% coverage on earlier selections, positive match-clustered
95% ROI lower bound, one-sided adjusted p < 0.05 (456 comparisons)
and a clean audit. No automatic promotion. Interim monitoring requires
an independent confirmation period before any policy decision.
No changes to 078 or the registered production policies.

First live activation 22:18:09.023 UTC, fit
`b98c615d955bfb7a36d4c865e18e5e5eefd0ad1bc70582b2c65f5ce5aee85d96`.
Protocol committed in c3bc1c8. Dry and write runs agreed on the training
digest, 1,062 scores across 143 matches, all shots on goal. The pre-fit
audit checked 2,374 score fingerprints with zero errors. All 12 current
future-match shot quotes predated the fit and yielded zero predictions.
No prospective ROI, Brier or CLV evidence yet.

The first dry run at 22:12:36 UTC had 1,053 eligible scores from 142
matches. Input coverage investigation found all 693 in-domain totalShots
scores missing role history. The V2 DB key is totalShots, the historical
model column uses totalShotsOnGoal. Corrected the new-quote loader,
preserving all old scores. No scoring of a category absent from a fit.
The first 079 fit therefore cannot predict total shots. New full-time
total-shot prices with histories and subsequent finished outcomes are
required before that category can enter future fits. Do not mix the
old missing-history cohort with corrected inputs as homogeneous evidence.

## 078 — Prospective V6 and market calibration, 2026-12-20

Dec 21, 00:02 UTC read of hosted 50696141831. The Dec 20 prospective
sample had 810 forecasts across 17 matches, zero pending or invalid,
zero selections and Brier 0.246927 for 078 and market versus 0.252644 for
V6. Fit used 6,260 rows from 146 matches and assigned V6 zero weight.
079 had zero forward observations, all four Brier values null as expected.
The 00:01:46 UTC policy comparison passed 0/20. V3 primary 734 settled
across 258 matches, -14.61% ROI (95% interval -23.68% to -5.32%).
V6 corners away/total 138 settled across 97 matches, -14.04% ROI
(-34.00% to +5.94%). Only 32 and 3 official closes respectively.

The 20:59:41 UTC hosted report on 50677506630 supersedes the first
observation below. It paired 648 forecasts from 14 matches, 162 pending,
zero invalid and no positive-EV selections. Match-weighted Brier was
0.245561 for 078 and market, 0.253954 for V6. ROI and mean CLV remain
undefined. The 20:47:01 fit used 6,098 rows from 143 matches and assigned
zero weight to V6. The 17:30:21 fit had 5,720 rows from 136 matches with
the same weight. The model cannot outperform its benchmark while identical.

At 21:02:49 UTC the first audited policy comparison here with strictly
later closing quotes reported zero eligible policies out of 20.
V3 primary had 726 settled across 255 matches, ROI -14.94% (clustered
95% interval -24.26% to -5.63%), 32/738 official comparisons averaging
-0.836%. V6 corners away/total had 136 settled on 95 matches, ROI
-14.26% (-34.40% to +6.18%), 3/138 official averaging -0.0031%.
These sparse closes are insufficient to establish a market edge.

The independent registered policy audit at 16:16:16 UTC on Dec 20 had
0/20 eligible for promotion. V3 primary had 709 settled on 247 matches,
ROI -15.13% (clustered 95% interval -24.56% to -5.70%). The V6 corners
away/total primary challenger had 135 on 94 matches, ROI -13.63%
(-34.28% to +7.07%). These figures concern the frozen online policies,
not the all-formula totals or the 078 shadow. Earlier registered CLV
summaries did not require a strictly later closing timestamp and should
not be used as evidence. Supersede them with the next strict evaluation.
No outcomes, score thresholds, models or policies changed.

First prospective outcome, 2026-12-20 16:13 UTC. The hosted evaluation on
50646989438 recorded 36 paired forecasts from one fixture, 522 pending,
zero invalid and no positive-EV selections. Match-weighted Brier loss
was 0.252660 for both 078 and market, 0.288298 for V6. ROI and mean
official CLV for 078 are undefined. Fit at 16:00:46 UTC used 5,396 rows,
130 matches, V6 coefficient 0. The sample, Brier, closing and ROI gates
were not met. The integrity check passed. Never infer skill from this
single match or treat correlated market snapshots as independent.

Status: UNPROVEN. Predeclared before fitting. Test whether shrinking V6
probabilities toward the same snapshot's two-sided no-vig market reduces
future Brier loss versus both inputs. Use only in-domain, timing-valid V6
corner scores on half lines, with verified artifact identity and canonical
finished results available at fit time. One total weight per match. Fit one
convex weight by least squares over the last 90 days with 45-day half-life
and 0.01 ridge toward the market. Require 30 different completed matches.
Refit automatically after settlement. Freeze each fit and use it only on
subsequent snapshots. No synthetic historical predictions, threshold search
or changes to the registered selection registry. All observations are shadow.

Compare on identical untouched scores and keep one virtual unit for positive
EV. No promotion without better match-weighted Brier than both comparators,
at least 300 settled selections across 150 matches, at least 80% official
T-10 coverage on earlier selections, positive mean official CLV, positive
match-clustered 95% ROI lower bound, family-adjusted p < 0.05 (at least 455
comparisons), and clean audits. A quote cannot beat itself. Only results
from after first live activation count. No automatic promotion.

First fit, 2026-12-20 08:18:52.912 UTC. Ran
`python scripts/forward_v2/train_adaptive_ev.py --dry-run`, then the same
command without the flag. 7,420 audited V6 rows, zero invalid, 5,326
eligible rows on 128 matches. Frozen model
`e5219b62f60798047ab74a112bc7a17cac727ea7a7ec8c1077fb2087d5d0fc64`
gave V6 weight 0 and market weight 1. This cannot outperform the same
market probability on Brier loss. No earlier quote is back-scored for 078.
Status remains UNPROVEN pending future prices and settlements.

At 11:55 UTC the live journal had 108 prospective 078 prices, none positive.
The hourly report compares all settled in-domain half-lines on the same
matches, computes each match's mean Brier loss before averaging matches,
and clusters the unit-stake ROI standard error by fixture. The two-sided
95% lower limit uses a Student t critical value with matches minus one
degrees of freedom. The positive ROI test is one-sided with Bonferroni
factor 455. Exclude T-10 selections from earlier-line coverage. This report
is monitoring only. Repeated looks require an independent confirmatory
window and integrity review before any promotion.

## All-formula forward journal is infrastructure, not a model result

Status on 2026-08-25: `VERIFIED` as immutable evaluation infrastructure and
`UNPROVEN` as evidence of comparative performance.

The active shadow registry now evaluates 16 frozen JS formula entrypoints and
the five existing frozen ML artifacts at each eligible exact odds snapshot.
Every valid positive-EV observation is tracked as a virtual 1u evaluation;
non-positive scores remain 0u calibration observations. This broad journal is
strictly separate from registered real selections. Only the frozen V6 policy
remains attached to the production forward-bet path.

No historical JS formula backfill is accepted as forward evidence. The JS
implementations depend on capture-time support inputs, so replaying old prices
with today's mutable support/team state would leak later information. Active
`js-v3` evidence therefore starts from actual first capture and preserves that
exact input payload, source fingerprint, probability, EV, and capture time.
Superseded unversioned and `js-v2` rows remain audit-only and stake-free.

The journal is designed to answer, after sufficient untouched outcomes:

- which formula family is calibrated and profitable for each exact
  statkey/scope/period/direction context;
- whether a formula's signal is stronger at T-3D, T-2D, T-1D, T-2H, T-30, or
  T-10 without collapsing those price observations into one fake bet;
- whether captured prices beat the official T-10 closing line; and
- whether apparent ROI survives sufficient settled bets, unique match
  clusters, league/time splits, CLV coverage, and multiple-comparison control.

Production volume at creation was 9,358 active observations, including 2,913
open positive-EV virtual bets over 4 matches. That count is operational proof
only. With 0 settled rows and 0 official closings it establishes neither ROI,
calibration, CLV, formula ranking, nor future edge. Groups are therefore shown
by evidence volume, never sorted as a leaderboard from early inspected ROI.

## Evaluation protocol

- Historical source: the normalized Offline V1 Parquet corpus.
- Primary targets: `cornerKicks`, `shotsOnGoal`, and `totalShots`.
- Odds must be strictly pre-match.
- One canonical observation per match, stat, period, and scope.
- `shotsOnGoal` and `totalShots` are over-only markets.
- Current-match outcomes and unversioned support rankings are forbidden features.
- Development model selection ends on 2026-04-30.
- May 2026 is reserved as the final chronological holdout.
- Candidate selection uses count/probability quality and calibration before ROI.
- ROI is calculated with flat one-unit stakes and exact win/push/loss rules.

## Experiment 000: Original Offline V1 Poisson

Status: invalidated by direct outcome leakage.

- Reported selections: 3,555
- Reported ROI: +20.09%
- Direct current-match feature columns: 16
- Leakage examples: current home/away corner, shots-on-goal, and shot values

The original feature selector accepted every numeric column containing
`__team_`, including the current match's `team_value`. The result cannot be used
as evidence of an edge.

## Experiment 001: Leakage-safe Offline V1 Poisson

Status: rejected.

- Input modeling rows: 14,033
- Unique matches: 1,089
- Numeric features: 276
- Categorical features: 4
- Selections: 3,494
- PnL: -341.63 units
- ROI: -9.78%

Window results:

| Test window | Bets | ROI |
| --- | ---: | ---: |
| 2026-02-19 to 2026-03-04 | 1,023 | -10.49% |
| 2026-03-05 to 2026-03-18 | 690 | -13.25% |
| 2026-03-19 to 2026-04-01 | 446 | -11.65% |
| 2026-04-02 to 2026-04-15 | 316 | -5.88% |
| 2026-04-30 to 2026-05-13 | 428 | -8.39% |
| 2026-05-14 to 2026-05-27 | 591 | -6.17% |

Conclusion: removing current-match outcomes eliminates the reported positive
signal. The old Poisson implementation remains a benchmark only.

## Experiment 002: Compact count-model candidates

Status: no general edge.

Development period ended on 2026-04-30. Five count candidates were compared
using identical chronological predictions and Poisson line probabilities.

| Model | Bets at 0% EV | ROI |
| --- | ---: | ---: |
| Market-residual HGB | 1,995 | -5.06% |
| Historical baseline | 2,049 | -10.42% |
| HGB Poisson | 1,709 | -11.11% |
| Poisson GLM | 2,633 | -11.33% |
| Unibet market anchor | 864 | -19.38% |

The market-residual model had the best count MAE (`2.110`) but its predicted
probabilities were severely overconfident. Predictions above 80% won only
51.6% of selected bets.

Full artifacts: `data/v2/ev_model/experiment_002/`.

## Experiment 003: Negative-binomial distribution

Status: no general edge; retained as the preferred count distribution.

Dispersion was estimated separately by stat, period, and scope using each
training window only. Negative binomial improved the residual model slightly:

- 0% EV gate: -4.63% ROI
- 5% EV gate: -4.69% ROI
- 10% EV gate: -4.52% ROI

The distribution fixed part of the Poisson overconfidence but did not create a
general profitable strategy.

Full artifacts: `data/v2/ev_model/experiment_003/`.

## Experiment 004: Sequential beta calibration

Status: no general edge; one segment promoted to holdout candidate.

Beta calibration was trained only on prior out-of-sample windows. It improved
Brier scores materially, but every overall strategy remained negative.

The strongest development segment was frozen as:

- Model: `hgb_poisson`
- Distribution: `negative_binomial`
- Stat: `cornerKicks`
- Period: `2ND`
- Scope: `home`
- Minimum calibrated EV: `2%`
- Development bets: `37`
- Development PnL: `+12.22` units
- Development ROI: `+33.03%`
- Window ROI: `+26.25%`, `+52.92%`, `+18.56%`
- Wins/losses: `24/13`
- Naive match bootstrap 95% interval: `+0.43%` to `+63.65%`

The interval does not correct for searching across multiple candidates. This
configuration is therefore only a pre-registered holdout hypothesis.

Full artifacts: `data/v2/ev_model/experiment_004/`.

## Frozen May holdout protocol

- Holdout dates: 2026-05-01 through 2026-05-24.
- No model, distribution, segment, direction, or threshold changes.
- The holdout is evaluated once.
- Flat one-unit staking.
- A positive result remains provisional until repeated in forward testing.

## Experiment 005/006: Frozen May holdout

Status: rejected.

The frozen `cornerKicks / 2ND / home` configuration was evaluated without
changing the model, distribution, calibration, segment, or EV threshold.

- Holdout bets: `32`
- Wins/losses: `15/17`
- Holdout PnL: `-0.61` units
- Holdout ROI: `-1.91%`
- First holdout window: `19` bets, `+0.05%` ROI
- Second holdout window: `13` bets, `-4.77%` ROI
- Naive bootstrap 95% interval: `-38.09%` to `+34.06%`

Conclusion: the development result did not replicate. The candidate must not be
promoted as a +EV production model.

Full artifacts:

- `data/v2/ev_model/experiment_005_holdout_predictions/`
- `data/v2/ev_model/experiment_006_holdout_calibration/`

## Experiment 007: Direct line classifiers

Status: promising probability model, unstable betting result.

Instead of predicting a count and imposing a count distribution, this
experiment predicted win/loss directly for every offered side. Two-sided
markets received a total sample weight of one per market.

| Model | Brier | Bets at 2% EV | ROI |
| --- | ---: | ---: | ---: |
| HGB classifier | 0.2441 | 184 | +2.68% |
| Logistic classifier | 0.2444 | 104 | -6.85% |
| Market probability | 0.2486 | 0 | 0.00% |

The HGB classifier beat the market baseline on Brier score, but its 2% EV
window results were `-5.21%`, `-2.34%`, `-3.74%`, and `+58.11%`. The aggregate
profit came entirely from the final 19-bet window and is not stable enough for
promotion.

Full artifacts: `data/v2/ev_model/experiment_007_line_classifier_dev/`.

## Experiment 008: Calibrated direct line classifier

Status: frozen secondary holdout hypothesis.

Sequential beta calibration removed the raw classifier's 2% result. The best
remaining development configuration was frozen as:

- Model: `hgb_classifier`
- Probability calibration: sequential beta calibration
- Minimum calibrated EV: `5%`
- Development bets: `77`
- Development PnL: `+3.91` units
- Development ROI: `+5.08%`
- Window ROI: `-6.53%`, `+0.28%`, `+48.57%`

The profit is again concentrated in the latest development window. This
configuration is evaluated unchanged on May and is not eligible for further
historical threshold adjustment afterward.

Full artifacts: `data/v2/ev_model/experiment_008_line_classifier_calibrated/`.

## Experiment 009/010: Frozen direct-classifier May holdout

Status: rejected.

The frozen `hgb_classifier` configuration was evaluated without changing the
model, calibration method, eligible markets, or 5% calibrated-EV threshold.

- Holdout bets: `233`
- Unique matches: `91`
- Wins/losses: `104/129`
- Holdout PnL: `-17.11` units
- Holdout ROI: `-7.34%`
- First holdout window: `52` bets, `-6.83%` ROI
- Second holdout window: `181` bets, `-7.49%` ROI
- Over bets: `70`, `-5.06%` ROI
- Under bets: `163`, `-8.33%` ROI
- Match-clustered bootstrap 95% interval: `-21.35%` to `+7.48%`

The negative result is consistent across both holdout windows and both
directions. Some small stat/period/scope slices were positive, but those slices
were inspected only after opening the holdout and are therefore exploratory,
not new evidence of an edge.

Conclusion: the direct classifier's development profit did not replicate. It
must not be promoted as a +EV production model.

Full artifacts:

- `data/v2/ev_model/experiment_009_line_classifier_holdout_predictions/`
- `data/v2/ev_model/experiment_010_line_classifier_holdout_calibrated/`

## Experiments 011-019: One-row-per-market classifiers

Status: one exploratory candidate, not independently proven.

The earlier direct classifier represented over and under as separate training
rows. The replacement predicts `P(over)` once per market and always derives
`P(under) = 1 - P(over)`. This removes incoherent two-sided probabilities.

Results through 2026-04-30:

| Experiment | Best relevant result | Decision |
| --- | --- | --- |
| 011 compact market model | Logistic Brier `0.2447`; all raw EV gates negative | Keep probability benchmark |
| 012 broad context history | Best Brier `0.2467`; all EV gates negative | Reject broad feature set |
| 013 side calibration | Logistic 5% gate: `112` bets, `+3.65%` ROI | Superseded by coherent calibration |
| 014/015 exact-line history | HGB 0% gate: `502` bets, `+2.41%`, one negative window | Reject as unstable |
| 016-019 compact full/coherent | Logistic 5% gate: `216` bets, `+5.07%` ROI | Exploratory only |

The coherent market-level calibration in experiments 018/019 preserved
complementary probabilities. It happened to select the same bets as the old
side calibration, so experiment 019 supersedes experiment 017 without changing
its ROI.

CLV cannot validate the 5% configuration: only `2/216` selected bets had a CLV
value and both values were zero.

## Experiment 020: Empirical Bayes exact-line hit rate

Status: rejected.

This experiment directly tested the proposed rule "historical hits against the
current line divided by historical matches." It used only matches before the
current kickoff, combined the team's attacking history with the opponent's
allowed history, deduplicated prior head-to-head matches, and shrank the
observed rate toward the current market probability with an eight-match prior.

- Brier: `0.2534`
- 0% EV gate: `1,798` bets, `-11.52%` ROI
- 5% EV gate: `1,207` bets, `-12.16%` ROI

Conclusion: an observed rate such as 8/10 is not a usable fair probability by
itself. Opponent, price, sample uncertainty, and non-stationarity matter.

Full artifacts: `data/v2/ev_model/experiment_020_empirical_bayes_line_dev/`.

## Experiment 021: Nested temporal calibration

Status: rejected.

Each 90-day training window was split into model-training and a final 21-day
calibration period. Both ended before the test period. Every model and EV gate
was negative; the logistic 5% gate returned `363` bets and `-8.83%` ROI.

Full artifacts: `data/v2/ev_model/experiment_021_nested_market_calibration_dev/`.

## Experiments 022-027: Window and recency robustness

Status: 45-day recency weighting retained.

| Configuration | Relevant result | Decision |
| --- | --- | --- |
| 60-day rolling window | Logistic 5% calibrated: `-10.00%` | Reject |
| 120-day rolling window | Logistic 5% raw: `+6.01%`; calibrated: `-1.40%`; only 1,044 predictions | Reject as sparse/unstable |
| 90-day window, 45-day half-life | Logistic 5% raw: `367` bets, `+6.49%` | Retain for robustness test |
| Same, sequentially calibrated | Logistic 5%: `118` bets, `-0.81%` | Do not calibrate |

The retained model uses training weights
`weight = 0.5 ** (age_days / 45)`. It was positive in three of four development
windows at a 5% EV gate. The uncalibrated logistic probabilities also had a
better development Brier score (`0.2448`) than the market (`0.2486`).

## Experiment 028: Recency model full-history replication

Status: superseded because snapshot-relative feature timing was incomplete.

The unchanged 90-day logistic model with 45-day recency weighting produced:

- 5% EV gate: `611` bets, `+37.87` units, `+6.20%` ROI
- May contribution: `244` bets, `+14.05` units, `+5.76%` ROI
- 5/6 full windows positive

A threshold robustness scan found a positive plateau around 6.5%-9.0% model
EV. A 7.5% gate was selected as a conservative midpoint:

- Bets: `360`
- Unique matches: `168`
- Wins/losses: `207/153`
- PnL: `+41.35` units
- ROI: `+11.49%`
- Positive windows: `6/6`
- May: `170` bets, `+19.03` units, `+11.19%` ROI
- Match-clustered 95% interval: `-0.55%` to `+23.29%`
- Bootstrap probability of positive ROI: `96.93%`

The result is broad across direction, primary stat, period, and scope. Removing
Serie A still leaves `250` bets at `+6.28%` ROI. Ligue 1 is negative.

This is not a clean confirmatory result. The 7.5% threshold was chosen after
multiple model and threshold comparisons, and May had already been inspected
by earlier experiments. The clustered interval also still includes zero.

Later inspection found that `12/360` selections used at least one historical
match result which occurred before the target kickoff but was not yet available
at the selected odds snapshot. There were `24` such historical observations.
This result must not be used as evidence for the shadow model.

Full artifacts: `data/v2/ev_model/experiment_028_compact_recency45_full/`.

## Experiment 029: Hierarchical segment models

Status: rejected.

Separate logistic relationships by stat and by stat/period/scope materially
overfit. The hierarchical 5% result was `1,438` bets at `-6.24%` ROI.

Full artifacts: `data/v2/ev_model/experiment_029_hierarchical_recency45_dev/`.

## Experiment 030: Frozen candidate integrity audit

Status: superseded; kickoff-relative checks passed but snapshot-relative
feature timing was not yet enforced.

- Prematch odds: `360/360`
- Odds at/after kickoff: `0`
- Missing snapshot or match start: `0`
- Snapshot source: `unibet-backtest snapshots.snapshot_fetched_at`
- Match-start source: `teamstats.kickoff_ts`
- Duplicate market/side exposures: `0/0`
- Settlement mismatches: `0`
- Forbidden model features: `0`
- Training rows at/after target match: `0`
- CLV coverage: `3/360` (`0.83%`)

Full artifacts: `data/v2/ev_model/experiment_030_frozen_candidate_audit/`.

## Experiment 031: Snapshot-as-of correction

Status: retained for shadow testing only.

Every rolling team statistic was rebuilt at the exact odds snapshot time. A
historical match becomes available only at:

`historical kickoff + 3 hours < target odds snapshot`

The correction excluded all `24` observations identified after experiment 030.
No observation at or after the target snapshot was used.

At the frozen 7.5% model EV gate:

- Bets: `363`
- Unique matches: `166`
- Wins/losses: `204/159`
- PnL: `+33.23` units
- ROI: `+9.15%`
- Positive walk-forward windows: `6/6`
- Match-clustered 95% interval: `-2.98%` to `+20.99%`
- Bootstrap probability of positive ROI: `93.08%`
- Prematch odds: `363/363`
- Settlement mismatches: `0`
- Duplicate market/side exposures: `0/0`
- Forbidden model features: `0`
- Snapshot-relative history leakage: `0`
- CLV coverage: `4/363` (`1.10%`)

The result remains materially uncertain. The interval includes zero, CLV is
almost absent, and the model/threshold were selected after many comparisons.
It permits shadow testing, not real-money promotion.

Full artifacts:

- `data/v2/ev_model/experiment_031_asof_snapshot_recency45_full/`
- `data/v2/ev_model/candidate_031_asof_snapshot/`
- `data/v2/ev_model/shadow_candidate_asof_v2/`

## Experiment 032: Extreme-edge abstention

Status: retained as the next shadow policy.

The snapshot-as-of model was stress-tested without changing its probability
estimator. Predictions above 25% model EV were treated as unsupported
extrapolation:

- 7.5%-10% EV: `161` bets, `+11.45%` ROI
- 10%-15% EV: `127` bets, `+10.28%` ROI
- 15%-25% EV: `56` bets, `+6.54%` ROI
- 25%+ EV: `19` bets, `-10.11%` ROI

The 25%+ group predicted a mean win probability of `63.71%` but won only
`42.11%`. The model is not allowed to convert this extrapolation into larger
confidence. The v3 policy therefore requires:

`7.5% < model EV < 25%`

With the upper abstention gate:

- Bets: `344`
- Unique matches: `165`
- Wins/losses: `196/148`
- PnL: `+35.15` units
- ROI: `+10.22%`
- Positive walk-forward windows: `6/6`
- Match-clustered 95% interval: `-2.51%` to `+22.40%`
- Bootstrap probability of positive ROI: `94.40%`
- Prematch odds: `344/344`
- Duplicate exposures and settlement mismatches: `0`

Additional fixed-policy stress results:

- Actual/model/market win probability: `56.98%` / `57.23%` / `48.10%`
- Model/market Brier: `0.2397` / `0.2480`
- Model/market log loss: `0.6721` / `0.6892`
- ROI after a 3% decimal-odds haircut: `+6.91%`
- ROI after a 5% decimal-odds haircut: `+4.71%`
- ROI after a 10% decimal-odds haircut: `-0.80%`
- Maximum historical drawdown: `-12.43` units
- Maximum losing streak: `10`
- ROI excluding Serie A: `+5.27%`
- Removing the five best match clusters leaves `+3.26%` ROI
- Removing the ten best match clusters leaves `-2.06%` ROI

The calibration metrics are better than the market on this selected history,
and the result survives moderate price degradation. Profit concentration is
still material: the ten best match clusters contribute `41.22` units against
total profit of `35.15` units. This is another reason not to promote before a
larger forward sample exists.

This is a risk-control improvement, not new confirmatory evidence. The cap was
introduced after inspecting the historical result, so it must be judged on
future prediction rows under a new model id:
`ev_logistic_recency45_asof_capped_v3`.

Full artifacts:

- `data/v2/ev_model/candidate_032_asof_capped/`
- `data/v2/ev_model/candidate_032_asof_capped/robustness/`
- `data/v2/ev_model/shadow_candidate_asof_capped_v3/`
- `models/ev/ev_logistic_recency45_asof_capped_v3/`

## Experiment 033: Market shrinkage and temporal policy selection

Status: challenger retained for future score-level evaluation; V3 unchanged.

The frozen experiment 031 predictions were used to test probability shrinkage
toward the market and correlated match exposure. No model was retrained and no
new outcome data was added.

Canonical-line audit:

- Model sample keys: `5,458`
- Sample keys with multiple modeled lines: `0`
- Maximum modeled lines per match/stat/period/scope: `1`

Therefore, V3 does not stack an alternate-line ladder. It can still select
different stat/period/scope segments from the same match, with up to six
historical bets on one match.

Fixed market blends use:

`p_blended = p_market + alpha * (p_model - p_market)`

Results at the unchanged 7.5%-25% EV gate:

- `alpha=1.00`, no match cap: `344` bets, `+10.22%`, `6/6` windows
- `alpha=1.00`, maximum three bets per match: `301` bets, `+7.81%`,
  `6/6` windows
- `alpha=0.75`, no match cap: `119` bets, `+4.61%`, `4/6` windows
- `alpha=0.75`, maximum three bets per match: `107` bets, `+6.31%`,
  `4/6` windows

A temporal challenger selected alpha only by Brier score on earlier OOS
windows, with two warmup windows and a maximum of three bets per match. On the
four later untouched-at-selection windows it produced:

- Bets: `93`
- Matches: `54`
- PnL: `+18.45` units
- ROI: `+19.84%`
- Positive windows: `4/4`
- Maximum drawdown: `-6.00` units
- Match-clustered 95% interval: `-2.05%` to `+40.63%`
- Bootstrap probability of positive ROI: `96.24%`

The chosen alpha was `1.00` for the first evaluation window and `0.75` for
the following three. This is promising, but 54 match clusters are insufficient
and the interval still crosses zero. A fixed 0.75 blend is not stable across
all six windows, so the nested result does not justify replacing V3.

An additional model-consensus gate requiring at least one of hierarchical
logistic, HGB, or residual HGB to show positive EV produced `275` bets,
`+10.83%` ROI, and `6/6` positive windows. Its clustered interval worsened to
`-3.67%` to `+24.67%`; consensus with historically losing models is therefore
rejected.

No segment is removed based on the displayed segment ROI. In particular,
shots-on-goal home (`19` bets, `+46.42%`) and negative segments are too small
for a defensible router. Experiment 029 already showed that separately fitted
segment models worsened generalization.

Full artifacts:

- `data/v2/ev_model/experiment_033_policy_optimization/`

## Experiment 034: Snapshot-horizon transfer audit

Status: V3 unchanged; forward capture policy expanded.

The historical V3 selections were compared with V2's production checkpoint
windows. This exposed a major forward-test mismatch:

- Historical V3 selections: `344`
- Covered by T-3D/T-2D/T-1D/T-10M: `59` (`17.15%`)
- Not covered by the original checkpoint windows: `285`
- Historical selections in the T-1D 18-36 hour window: `0`
- Historical selections 1-18 hours before kickoff: `239`

The largest historical horizon buckets were:

- 1-3 hours: `77` bets, `+0.66%` ROI
- 3-6 hours: `6` bets, `+73.17%` ROI
- 6-12 hours: `114` bets, `+11.62%` ROI
- 12-18 hours: `42` bets, `+28.24%` ROI
- 36-60 hours: `42` bets, `-13.93%` ROI

The small buckets must not be interpreted as standalone edge estimates. The
important result is coverage: a forward test that only captures the original
four checkpoints does not reproduce the historical information horizon on
which V3 selected most bets.

Two supplementary research checkpoints were added:

- `T_MINUS_12H`: 6-18 hours before kickoff
- `T_MINUS_2H`: 1-6 hours before kickoff

The original four required checkpoints remain unchanged. The expanded policy
covers `298/344` historical selection horizons (`86.63%`), an increase of
`239` rows. This changes data collection, not model probabilities or EV rules.

The first attempted real T-12H capture correctly produced zero rows because
the four apparent 18:00 fixtures had become `postponed`; the target loader
excluded them. Replay and policy tests verify the new windows until a real
playable fixture becomes due.

Full artifacts:

- `data/v2/ev_model/experiment_034_snapshot_horizons/`

## Experiment 035: Snapshot-as-of exact-line hit history

Status: rejected; V3 unchanged.

The exact-line hit-rate hypothesis from experiment 020 was rebuilt at the
exact odds snapshot. Historical statistics became eligible only after:

`historical kickoff + 3 hours < target odds snapshot`

This excluded `24` observations that a kickoff-only history would have used.
No observation at or after the target snapshot was used. Features included
attack, opponent-allowed, combined hit/push rates, sample counts, and an
Empirical-Bayes posterior shrunk toward the current market probability.

Results:

- Empirical-Bayes line model, 5% gate: `1,660` bets, `-10.34%` ROI
- Logistic model with line-history features, V3 7.5%-25% gate:
  `551` bets, `-26.97` units, `-4.89%` ROI
- Positive logistic windows: `1/6`
- Nested Brier-selected market shrinkage: `80` bets, `+8.49%` ROI,
  but only `2/4` positive windows
- Nested match-clustered 95% interval: `-12.63%` to `+29.11%`

The raw "hits divided by matches" signal is not sufficient. Adding it to the
model materially worsens probability quality and betting stability. Positive
small segments and fixed shrinkage variants are not promoted because they were
found after inspecting outcomes and do not generalize across windows.

Full artifacts:

- `data/v2/ev_model/experiment_035_asof_line_history_recency45_full/`

## Experiment 036: Snapshot-horizon-aware classifier

Status: rejected; V3 unchanged.

The compact snapshot-as-of model was extended with only two predefined timing
features: a categorical prematch horizon bucket and log-transformed hours to
kickoff. Buckets were defined from the production capture schedule before
examining the result; no profitable historical horizon was selected.

Results:

- Brier: `0.2472` versus market `0.2485`
- Raw 7.5%-25% EV policy: `625` bets, `-24.78` units, `-3.96%` ROI
- Positive raw-policy windows: `4/6`
- Nested Brier-selected shrinkage: `189` bets, `+15.28` units,
  `+8.08%` ROI and `4/4` positive later windows
- Nested match clusters: `84`
- Nested 95% interval: `-7.90%` to `+23.99%`
- Bootstrap probability of positive ROI: `83.84%`

The nested result is positive but less statistically convincing than the
existing V3 challenger: its lower bound is materially below zero and the raw
model loses money. Horizon features are therefore not promoted or added to the
production artifact.

Full artifacts:

- `data/v2/ev_model/experiment_036_asof_horizon_recency45_full/`

## Experiment 037: Nested temporal logistic regularization

Status: retained as a score-only shadow challenger; V3 unchanged.

The compact V3 feature set was retained, but logistic regularization was
selected independently inside every walk-forward window. Each outer test
window used a 90-day training history. Only the final part of that earlier
training history was used as an inner validation window to choose `C` by Brier
score; the chosen model was then refit on the complete earlier 90-day window.
No outer test outcome was used for model or policy selection.

Primary 21-day inner-validation result:

- Bets: `173`
- Match clusters: `99`
- Profit: `+23.21` units
- ROI: `+13.42%`
- Positive outer windows: `5/6`
- Maximum drawdown: `-10.48` units
- Match-clustered 95% interval: `-2.81%` to `+28.83%`
- Bootstrap probability of positive ROI: `94.712%`
- Timing, duplicate-exposure, and settlement violations: `0`

Predefined robustness variants were all historically positive and all had
`5/6` positive outer windows:

- 14-day validation: `144` bets, `+13.55%` ROI,
  95% interval `-5.09%` to `+31.50%`
- 28-day validation: `138` bets, `+13.04%` ROI,
  95% interval `-5.42%` to `+30.72%`
- 42-day validation: `97` bets, `+9.23%` ROI,
  95% interval `-11.27%` to `+29.85%`
- 21-day validation without `C=2`: `170` bets, `+14.27%` ROI,
  95% interval `-2.68%` to `+30.52%`
- 21-day strong-regularization grid: `162` bets, `+15.43%` ROI,
  95% interval `-1.14%` to `+31.39%`

The result is more stable than the rejected feature expansions, but every
confidence interval still crosses zero. The same historical November-May data
has also been inspected repeatedly. Promoting V4 or tuning stat/scope segments
from these outcomes would therefore increase overfitting rather than prove an
edge.

Full artifacts:

- `data/v2/ev_model/experiment_037_nested_regularization_full/`
- `data/v2/ev_model/experiment_037_nested_regularization_full/robustness/`

## Experiment 038: Candidate falsification and regime audit

Status: neither candidate confirmed; V3 remains primary shadow model.

This experiment did not search for another profitable subgroup. It attempted
to reject the already frozen V3 and V4 candidates using match-clustered
inference, leave-one-league-out, leave-one-test-window-out, calibration, and
recorded-price degradation. A conservative Bonferroni-style correction used
the `37` numbered experiments already inspected. That correction is not a
claim that the experiments are independent; it deliberately raises the
evidence bar.

V3:

- `344` bets, `165` matches, `+35.15` units, `+10.22%` ROI
- Match-clustered 95% interval: `-2.51%` to `+22.40%`
- One-sided centered-bootstrap null p-value: `0.0517`
- Experiment-count adjusted p-value: `1.0`
- Every leave-one-league-out result remained positive
- Minimum leave-one-league-out ROI: `+5.27%` without Serie A
- Every leave-one-window-out result remained positive
- Minimum leave-one-window-out ROI: `+8.52%`
- ROI after removing `0.10` from every winning decimal price: `+4.52%`
- Selected-bet Brier: model `0.2397`, market `0.2480`

V4:

- `173` bets, `99` matches, `+23.21` units, `+13.42%` ROI
- Match-clustered 95% interval: `-2.92%` to `+28.90%`
- One-sided centered-bootstrap null p-value: `0.0455`
- Experiment-count adjusted p-value: `1.0`
- Every leave-one-window-out result remained positive
- Removing Serie A produced `107` bets at `-0.78%` ROI
- Serie A contributed `+24.04` units versus `+23.21` total units
- ROI after removing `0.10` from every winning decimal price: `+7.64%`
- Selected-bet Brier: model `0.2421`, market `0.2515`

V3 is the stronger broad candidate because its edge survives every league and
outer-window jackknife. V4 is historically more profitable but materially
dependent on Serie A and remains a score-only challenger. Neither model meets
the predeclared confirmation gate because both clustered intervals cross zero
and neither survives the experiment-count correction.

Before any score selection had settled, the initial nine forward policies were
frozen in:

- `models/ev/score_policy_registry_v1.json`

They include the unchanged V3 primary policy plus model/stat diagnostics and
V4 corner challengers. Their registry fingerprint is persisted with every
score-policy audit. These policies do not create extra bets; they evaluate
the same immutable all-side scores and must be treated as one
multiple-comparison family.

Registry V1 was superseded before settlement by V2, which adds one
exposure-capped policy and freezes explicit promotion gates. V1 remains stored
for audit history.

Full artifacts:

- `data/v2/ev_model/experiment_038_candidate_falsification/`

## Experiment 039: Registered stat/scope policy diagnostics

Status: V4 corners away/total retained as the strongest score-only forward
hypothesis; no policy promoted.

The ten policies frozen in `score_policy_registry_v2.json` were evaluated as
one comparison family. The correction count was `47`: the previous `37`
numbered experiments plus all ten registered policies. Filters were applied
to the frozen V3/V4 historical selections; no new threshold, league, period,
or direction search was performed in this audit.

Only one policy passed the mechanical gate:

`v4_corners_away_total_challenger`

- Model: V4 nested temporal regularization
- Market: corners
- Scopes: away team and match total
- Periods: generic; `ALL`, `1ST`, and `2ND` preserved
- EV gate: strictly `7.5%` to `25%`
- Bets: `121`
- Match clusters: `77`
- Profit: `+34.53` units
- ROI: `+28.54%`
- Match-clustered 95% interval: `+8.23%` to `+47.52%`
- Family-adjusted one-sided p-value: `0.0376`
- Every leave-one-league-out result positive
- Minimum leave-one-league-out ROI: `+15.74%`
- Every leave-one-window-out result positive
- Minimum leave-one-window-out ROI: `+25.46%`
- ROI after removing `0.10` from each winning price: `+21.93%`
- Model Brier: `0.2312` versus market `0.2543`

All other registered policies failed at least one mechanical criterion. V3
all-target remains the broad primary policy at `+10.22%`, while V4 all-target
remains too dependent on Serie A. Shots-on-goal samples are small and
total-shots policies are historically negative.

The exposure-capped version keeps only the highest modeled EV per match:

- Bets/matches: `77/77`
- Profit: `+21.26` units
- ROI: `+27.61%`
- Match-clustered 95% interval: `+5.96%` to `+48.68%`
- Every leave-one-league/window result positive
- Family-adjusted p-value: `0.2021`

This proves the raw ROI is not created by duplicate or stacked match
exposure, but the smaller sample does not pass the 47-test significance gate.
It remains a separate score-only challenger.

The passing result is still not confirmatory evidence. The away/total scope
hypothesis was created after historical scope outcomes had been inspected.
Its valid role is therefore a frozen, score-only forward challenger. Its
filters, EV gate, registry fingerprint, and ten-policy comparison family were
persisted before any current forward selection settled. It must not create
additional `forward_bets`, and its policy cannot be changed after outcomes
arrive.

Registry V2 also freezes the forward promotion gate:

- At least `300` settled bets
- At least `150` independent match clusters
- At least `80%` CLV coverage
- Positive mean CLV
- Positive match-clustered 95% lower bound
- Ten-policy adjusted p-value below `0.05`
- Zero timing, outcome, duplicate, and feature-audit errors

The automated evaluator currently reports `insufficient_evidence` for all ten
policies: both model archives have audit status `ok`, but there are `0`
settled score selections and `0%` closing-line coverage.

Full artifacts:

- `data/v2/ev_model/experiment_039_registered_policy_diagnostics/`

## Experiment 040: Prior-window-only scope routing

Status: strong temporal support for away/total corners; research-only router.

A prequential router tested whether the V4 scope pattern could have been
learned without reading the current or future test window. For each outer
walk-forward window, it calculated each scope's sample and ROI from earlier
outer windows only. The router then either included or abstained from home,
away, and total for the target window.

The predefined grid contained:

- Cold start: include or abstain
- Minimum prior bets per scope: `5`, `10`, `20`, or `30`
- Minimum prior ROI: `0%`, `5%`, or `10%`
- One additional one-bet-per-match sensitivity
- Router variants: `25`
- Total corrected comparison family: `72`

Temporal integrity:

- Router decision rows using future outcomes: `0`
- Prior-window timestamps at/after target window: `0`

The central abstain rule required at least `10` earlier bets and positive
earlier ROI before enabling a scope:

- Bets: `86`
- PnL: `+30.53` units
- ROI: `+35.50%`
- Match-clustered 95% interval: `+14.22%` to `+54.80%`
- 72-test adjusted p-value: `0.0101`
- Every leave-one-league/window result positive

The result was not isolated to one router setting. Abstain variants with
minimum samples `5`, `10`, and `20`, and prior-ROI gates from `0%` to `10%`,
passed the mechanical gate. Their ROI ranged from `+31.81%` to `+38.80%`.
The strongest displayed variant used `20` prior bets and a `0%` gate:

- Bets: `71`
- ROI: `+38.80%`
- Clustered 95% interval: `+17.12%` to `+58.82%`
- 72-test adjusted p-value: `0.0029`

The one-bet-per-match sensitivity retained:

- Bets/matches: `53/53`
- ROI: `+34.11%`
- Clustered 95% interval: `+9.26%` to `+57.62%`
- Every leave-one-league/window result positive
- Adjusted p-value: `0.1526`

This substantially improves the temporal plausibility of the away/total
corner signal: after one observation window, earlier data repeatedly routes
later windows away from the losing home scope. It is still not untouched
confirmation because the router family was designed after the historical
scope pattern had been inspected. It therefore does not replace the frozen
forward registry or authorize real stakes.

Full artifacts:

- `data/v2/ev_model/experiment_040_prequential_scope_router/`

## Experiment 041: Exact scope-identity placebo

Status: scope identity not confirmed; away/total remains a forward hypothesis.

The central prequential router's result could be caused by two different
effects:

1. Away/total is a persistent profitable identity.
2. The router skips the first negative window and later V4 corner windows are
   generally profitable regardless of scope.

To separate them, home, away, and total labels were independently permuted in
every outer test window. All `6^6 = 46,656` possible scope-label sequences were
enumerated exactly. Each permutation preserved the original window's bet
counts, payouts, correlation structure, and router timing.

Results:

- Observed router: `86` bets at `+35.50%` ROI
- Null mean ROI: `+25.82%`
- Null 95% range: `+15.14%` to `+39.02%`
- Exact one-sided scope-identity p-value: `0.0790`
- 73-test adjusted p-value: `1.0`
- Delayed all-scope baseline: `106` bets at `+26.42%` ROI
- Incremental observed router improvement: `+9.08` percentage points

The router is better than simply skipping the first window and enabling every
scope, but the observed scope identity is not unusual enough at the 5% level.
Experiment 040 therefore demonstrates temporal corner-model strength and
useful abstention, but not a confirmed causal away/total segment. The static
away/total policy remains valid as a frozen forward hypothesis because it was
registered before outcomes, but its historical interpretation is explicitly
downgraded.

Full artifacts:

- `data/v2/ev_model/experiment_041_scope_identity_placebo/`

## Experiment 042: V3 versus V4 model attribution

Status: V4 probably improves selectivity; superiority not confirmed.

V3 and V4 were compared under the identical policy:

- Stat: corners
- Scopes: away and total
- Periods: all supported
- EV gate: strictly `7.5%` to `25%`

This separates the probability model from the post-model policy filter.

Results:

- V3: `228` bets, `132` matches, `+14.37%` ROI
- V4: `121` bets, `77` matches, `+28.54%` ROI
- Observed V4 minus V3 ROI: `+14.17` percentage points
- Paired match-clustered 95% difference interval:
  `-0.64` to `+28.81` points
- Bootstrap probability V4 is superior: `97.01%`
- Paired one-sided p-value: `0.0299`
- 74-test adjusted p-value: `1.0`

Selection attribution:

- Common selections: `104` at `+24.71%` ROI
- V3-only selections: `124` at `+5.69%` ROI
- V4-only selections: `17` at `+51.94%` ROI
- V3/V4 probability Brier on the shared policy universe:
  `0.247706` / `0.247544`

V4's gain is not explained only by the scope filter. Stronger regularization
makes it materially more selective, removing many low-return V3 selections
and adding a small, high-return set. However, the unique V4 sample is only
`17`, the paired interval crosses zero, and the inspected-experiment
correction removes significance. V4 remains a score-only challenger.

Full artifacts:

- `data/v2/ev_model/experiment_042_v3_v4_model_attribution/`

## Experiment 043: V4 EV-threshold sensitivity

Status: broad 5%-7.5% plateau; frozen 7.5%-25% gate retained.

The V4 corners away/total policy was rerun across `24` combinations:

- Minimum EV: `5%`, `6.5%`, `7.5%`, `9%`, `10%`, or `12.5%`
- Maximum EV: `20%`, `25%`, `30%`, or none
- Total corrected comparison family: `98`

Representative results:

| Minimum/maximum EV | Bets | ROI | Clustered 95% interval |
| --- | ---: | ---: | --- |
| 5% / 20% | 241 | +17.49% | +2.20% to +32.28% |
| 6.5% / 20% | 163 | +25.34% | +7.41% to +42.34% |
| 7.5% / 20% | 120 | +29.61% | +9.40% to +48.79% |
| 7.5% / 25% | 121 | +28.54% | +8.57% to +47.36% |
| 9% / 25% | 77 | +15.53% | -9.17% to +39.36% |
| 12.5% / 25% | 24 | -14.25% | -53.26% to +25.50% |

The profitable region is not a single lucky cutoff: minimum EV from `5%`
through `7.5%` remains positive with positive raw clustered lower bounds.
However, stricter model-EV is not better. Samples collapse above `9%`, and the
extreme `12.5%+` tail is negative. Removing the upper bound also consistently
reduces ROI.

This supports the existing abstention design and rejects extrapolation from
extreme predicted edges. No threshold was changed because every variant is
based on inspected outcomes and none passes the 98-test correction.

Full artifacts:

- `data/v2/ev_model/experiment_043_v4_policy_thresholds/`

## Experiment 044: V4 selection negative controls

Status: model selectivity supported; forward confirmation still required.

The V4 corners away/total return could still be a generic direction or market
bias rather than useful model selection. Four deterministic baselines and
three random-selection placebos were therefore tested on the same prediction
universe.

Deterministic baselines:

- V4 selected: `121` bets at `+28.54%` ROI
- Always under: `2,230` bets at `-3.10%` ROI
- Always over: `2,230` bets at `-12.50%` ROI
- Always choose market favorite: `-8.05%` ROI
- Always choose market longshot: `-7.31%` ROI

Random placebos used `100,000` iterations and a total comparison family of
`101`:

| Placebo | Null mean ROI | Null 95% range | Raw p | Adjusted p |
| --- | ---: | --- | ---: | ---: |
| Same window/scope/period/direction counts | -0.64% | -16.46% to +15.14% | 0.000160 | 0.0162 |
| Random side in the same exact market | -6.20% | -23.04% to +10.70% | 0.000070 | 0.0071 |
| Random market in the same selected match | -7.54% | -28.17% to +13.19% | 0.000380 | 0.0384 |

For the same-match test, the V4 policy was capped to one highest-EV selection
per match and retained `+27.61%` observed ROI. Therefore, neither generic
unders, broad market direction, match selection alone, nor the chosen
period/scope/direction composition explains the result. The exact model
market/side selection contains measurable historical information.

These controls strengthen the claim that V4 is identifying historically
mispriced lines. They do not make the away/total policy untouched, and the
permutation tests do not replace match-clustered forward inference. V4 remains
score-only until the frozen registry accumulates real closing lines and
settled outcomes.

Full artifacts:

- `data/v2/ev_model/experiment_044_v4_selection_placebos/`

## Experiment 045: Forward training-domain audit

Status: required safety gate; current Brazilian scores are diagnostic only.

The frozen V3 and V4 artifacts were inspected directly instead of inferring
their training support from filenames or manifests. Both fitted OneHot
encoders contain:

- Leagues: A-League Men, Bundesliga, La Liga, Ligue 1, Premier League,
  and Serie A
- Periods: 1ST, 2ND, and ALL
- Scopes: away, home, and total
- Stats: cornerKicks, shotsOnGoal, and totalShots

The first live score archive contains `96` rows across two matches:

- V3 scores: `48`
- V4 scores: `48`
- League on every row: `Brasileirão Série A`
- In-domain scores: `0`
- Out-of-domain scores: `96`

The sklearn encoder is configured with `handle_unknown="ignore"`. Without an
explicit audit, Brazilian league identity would therefore silently become an
all-zero league vector while the model still returned probabilities.

The score evaluator now extracts the fitted categorical domain from each
serialized artifact and applies it before policy selection. Out-of-domain
scores remain immutable in `ev_model_scores`, but are excluded from selection,
settlement ROI, CLV, and promotion evidence. A missing model domain also fails
closed by yielding zero eligible scores.

This does not prove that the Brazilian scores are wrong. It proves that the
existing European/Australian training data cannot validate them. Brazil needs
its own leakage-safe historical training sample, or untouched forward evidence
under a separately registered exploratory policy, before it can be considered
supported.

## Experiment 046: Stat-specific nested models

Status: corners rejected; shot models remain undersized diagnostics.

The exact V4 nested temporal procedure was trained separately for each primary
stat. No period, scope, direction, or threshold was selected from outcomes.
Shots and shots on target remained over-only because those are the available
Unibet markets.

| Stat model | Bets | ROI | Positive windows | Windows with bets |
| --- | ---: | ---: | ---: | ---: |
| cornerKicks | 199 | -0.26% | 4 | 6 |
| shotsOnGoal | 19 | +25.21% | 3 | 4 |
| totalShots | 25 | +40.80% | 2 | 2 |

The independent corner model loses the profitable global V4 behavior, showing
that cross-stat shrinkage is useful rather than harmful. The shot results are
too small and occur in too few outer windows to support separate artifacts.
They remain forward hypotheses only.

## Experiment 047: League-agnostic transfer

Status: rejected.

League identity was replaced by one constant category while every other
feature, window, nested regularization choice, and EV rule remained unchanged.
This tests whether removing league-specific coefficients creates a model that
can safely generalize to unseen competitions.

- Bets/matches: `141/96`
- ROI: `+0.94%`
- Positive windows: `3/6`
- Corners: `+2.46%`
- Shots on target: `-26.56%`

Removing league identity destroys most of the edge. It does not justify using
the existing artifact in Brazil; unseen-league predictions remain OOD.

## Experiment 048: Market-anchor feature transforms

Status: rejected; V4 feature contract unchanged.

Three predefined compact extensions were tested: logit-transformed market
probability, leakage-safe baseline-minus-market lambda gaps, and both together.

| Variant | Bets | ROI | Positive windows |
| --- | ---: | ---: | ---: |
| market logit | 175 | +10.82% | 5/6 |
| lambda gaps | 186 | +9.95% | 4/6 |
| logit + lambda gaps | 198 | +6.57% | 4/6 |

All three trail V4's unchanged `+13.42%`. The transforms add complexity
without improving generalization and were not added to production features.

## Experiment 049: Temporally local stat balancing

Status: rejected.

To test whether the larger corner sample overwhelms the two over-only targets,
training weights were partially or fully balanced by stat inside each inner
and outer training window. Counts from the target window were never used.

| Balance power | Bets | ROI | Positive windows |
| --- | ---: | ---: | ---: |
| 0.5 | 219 | +7.13% | 4/6 |
| 1.0 | 271 | +0.48% | 4/6 |

Both shot groups remained negative under the balancing policies. Reweighting
does not solve their limited information and is disabled by default.

## Experiment 050: Fixed V3/V4 probability ensemble

Status: 75% V3 / 25% V4 retained as a score-only broad challenger.

Three fixed probability averages were tested under the unchanged 7.5%-25% EV
gate. This changes model variance but does not inspect or filter a segment.

| V4 weight | Bets | Matches | ROI | Positive windows |
| ---: | ---: | ---: | ---: | ---: |
| 25% | 279 | 143 | +13.05% | 6/6 |
| 50% | 237 | 129 | +12.08% | 5/6 |
| 75% | 198 | 111 | +7.39% | 5/6 |

The 25% V4 ensemble has:

- PnL: `+36.42` units
- Match-clustered 95% interval: `-0.11%` to `+25.89%`
- Raw one-sided p-value: `0.0236`
- 116-search adjusted p-value: `1.0`
- Minimum leave-one-league ROI: `+6.94%`
- Minimum leave-one-window ROI: `+11.26%`
- ROI after removing 0.10 decimal odds from every win: `+7.25%`
- Model/market Brier on selections: `0.2380 / 0.2480`

A one-per-match cap retained `143` bets at `+9.80%`, with a `-6.69%` lower
bound. Stacked match exposure therefore contributes to precision but is not
the sole source of positive return.

Against V3, the ensemble improves ROI by `+2.84` points and full-universe
Brier by `0.000158`. The paired difference interval is `-2.75` to `+8.61`
points with only `83.42%` bootstrap probability of superiority. It is not
proven better than V3 and cannot create bets.

The frozen artifact is:

`models/ev/ev_ensemble_v3_75_v4_25_shadow/`

## Experiment 051: Ensemble consensus sensitivity

Status: no replacement; V5 weights unchanged.

Two additional deterministic consensus rules were tested:

- Conservative minimum of V3/V4 side probabilities:
  `147` bets, `+14.78%`, `5/6` positive windows
- Mean in log-odds space:
  `237` bets, `+12.08%`, `5/6` positive windows

The conservative rule raises ROI by shrinking the sample but still loses in
the first outer window and remains negative for total shots. It was inspected
after the fixed ensemble family and is not promoted. V5 keeps the simpler
75/25 arithmetic probability average.

Full reproducible artifacts:

- `data/v2/ev_model/experiment_046_stat_specific_nested/`
- `data/v2/ev_model/experiment_047_league_agnostic_nested/`
- `data/v2/ev_model/experiment_048_market_anchor_features/`
- `data/v2/ev_model/experiment_049_stat_balanced_nested/`
- `data/v2/ev_model/experiment_050_v3_v4_ensembles/`
- `data/v2/ev_model/experiment_051_v3_v4_consensus/`

## Experiment 052: Sequential V5 calibration

Status: rejected; V5 remains uncalibrated.

Beta calibration was fitted only on earlier completed outer test windows, with
at least `250` historical markets globally and `100` per stat before a
stat-specific calibrator could be used. The first outer window was never used
to calibrate itself.

- Eligible markets: `3,819`
- Raw/calibrated Brier: `0.246865 / 0.246524`
- Bets/matches: `97/64`
- PnL/ROI: `-1.70` units / `-1.75%`
- Positive windows: `2/5`
- Shots-on-goal selections: `0/5` wins

Calibration marginally improves average probability error but materially
worsens selection and ROI. It is not added to V5.

## Experiment 053: Prequential ensemble-weight selection

Status: temporal support for the fixed V5 weight not found.

For each outer test window, the ensemble weight was selected by Brier score
using completed earlier outer windows only. Candidate V4 weights were fixed at
`0`, `0.25`, `0.50`, `0.75`, and `1.0`. No current-window ROI or outcome was
used. The first window used a neutral 50/50 default.

Selected V4 weights by window:

`0.50, 0.50, 0.75, 0.50, 0.75, 0.75`

Results:

- Cold-default bets/matches: `216/123`
- Cold-default ROI: `+8.19%`
- Positive windows: `5/6`
- Cold-abstain bets/matches: `154/86`
- Cold-abstain ROI: `+12.52%`
- Total-shots ROI under the router: `-36.33%`

Earlier-window Brier does not learn the historically best fixed 25% V4
weight. The fixed V5 ensemble remains a valid pre-registered forward
hypothesis, but its exact weight is explicitly data-selected and not supported
by this temporal routing test.

## Experiment 054: Leave-one-league training transfer

Status: rejected; OOD gate confirmed as mandatory.

In every outer window, fixed-C V4 was trained on five known leagues and scored
the sixth league as an unseen OneHot category. Training remained rolling,
recency-weighted, and strictly before the target window. This directly
simulates the mechanism that would otherwise score Brazil without Brazilian
training history.

- Bets/matches: `63/44`
- PnL/ROI: `-5.20` units / `-8.25%`
- Positive windows: `2/6`
- Bundesliga: `5` bets at `-100%`
- Ligue 1: `14` bets at `-25.07%`
- Premier League: `18` bets at `-1.44%`
- Shots on goal: `5` bets at `-53.40%`

Unknown-category transfer fails even among the six competitions already
present elsewhere in the dataset. No current V3/V4/V5 score from an unseen
league may count as policy evidence.

## Experiment 055: Exact-as-of cross-stat context

Status: rejected.

Eight prior-match stat families were rebuilt at the exact odds snapshot:
possession, big chances, corners, xG, fouls, shots on goal, total shots, and
yellow cards. Home/away, for/against, all/role, and 5/10-match means produced
`128` context features in addition to the compact contract.

Leakage audit:

- Rows: `14,033`
- Historical observations excluded because unavailable at snapshot: `192`
- Observations at/after snapshot used: `0`
- Rows without context history: `0`

Results:

- Total features: `166`
- Bets/matches: `911/251`
- PnL/ROI: `-91.26` units / `-10.02%`
- Positive windows: `0/6`
- Corners: `-8.80%`
- Shots on goal: `-14.83%`
- Total shots: `-26.40%`

The expanded context is strongly harmful despite correct timing.

## Experiment 056: Reduced exact-as-of context

Status: rejected; compact target-stat features retained.

Three predefined 10-match context profiles tested whether Experiment 055
failed only because of dimensionality:

| Context profile | Extra features | Bets | ROI | Positive windows |
| --- | ---: | ---: | ---: | ---: |
| xG + big chances | 16 | 277 | +2.53% | 4/6 |
| xG + big chances + possession | 24 | 302 | +3.84% | 4/6 |
| corners + shots + shots on goal | 24 | 266 | +6.08% | 3/6 |

All reduced profiles trail the compact V3/V4/V5 models and have weaker window
stability. Cross-stat context is not added to the artifact contract.

## Experiment 057: Prequential stat partial pooling

Status: rejected.

Global V4 predictions were blended with the independently trained stat model.
For each stat and outer window, the local weight was selected by Brier score
using completed earlier outer windows only. Candidate local weights were
fixed at `0`, `0.10`, `0.25`, `0.50`, `0.75`, and `1.0`; at least `250`
prior markets were required.

- Bets/matches: `237/119`
- PnL/ROI: `+6.35` units / `+2.68%`
- Positive windows: `4/6`
- Match-clustered 95% interval: `-12.21%` to `+17.51%`
- Probability positive: `63.89%`
- Paired ROI difference versus V4: `-10.74` percentage points
- Total-shots ROI: `-10.69%`

Prequential Brier selection rapidly assigned high weight to the inferior local
corner model and did not produce a stable shot edge. Partial pooling at the
prediction layer is not retained.

Full artifacts:
`data/v2/ev_model/experiment_057_prequential_partial_pooling/`.

## Experiment 058: Regularized stat slope deviations

Status: historically positive, but rejected as a V4 replacement.

Instead of replacing the global model with small stat-specific models,
shots-on-goal and total-shots received regularized slope deviations inside
the shared nested temporal logistic model. Corners remained the reference
relationship.

| Interaction profile | Bets | ROI | Positive windows | Clustered 95% interval |
| --- | ---: | ---: | ---: | --- |
| Market deviations | 183 | +6.17% | 4/6 | -10.15% to +22.22% |
| Expected-history deviations | 198 | +10.99% | 5/6 | -4.34% to +25.76% |
| Compact core deviations | 188 | +11.49% | 5/6 | -4.91% to +27.15% |

Both history variants were positive for all three stats and survived every
leave-one-league/window exclusion. They still trailed V4, worsened paired
Brier score, and had confidence intervals crossing zero.

Full artifacts:
`data/v2/ev_model/experiment_058_regularized_stat_interactions/`.

## Experiment 059: Stat-interaction ensemble sensitivity

Status: rejected; no new artifact.

Fixed V4/interaction probability blends were evaluated at interaction weights
of `10%`, `25%`, and `50%`.

| Interaction model | Weight | Bets | ROI | Positive windows |
| --- | ---: | ---: | ---: | ---: |
| Expected history | 10% | 174 | +12.94% | 5/6 |
| Expected history | 25% | 171 | +14.04% | 5/6 |
| Expected history | 50% | 175 | +12.53% | 5/6 |
| Compact core | 10% | 174 | +12.94% | 5/6 |
| Compact core | 25% | 171 | +13.83% | 5/6 |
| Compact core | 50% | 173 | +13.64% | 5/6 |

Three-model V3/V4/interaction consensus variants were also inspected.

| Interaction model | Aggregation | Bets | ROI | Positive windows |
| --- | --- | ---: | ---: | ---: |
| Expected history | Minimum | 124 | +15.95% | 5/6 |
| Expected history | Median | 178 | +8.92% | 5/6 |
| Expected history | Mean | 204 | +11.18% | 5/6 |
| Compact core | Minimum | 117 | +14.52% | 5/6 |
| Compact core | Median | 179 | +7.41% | 4/6 |
| Compact core | Mean | 201 | +9.90% | 5/6 |

Every variant remained negative for total shots and none improved V4's window
stability. The best aggregate ROI was selected after inspection and therefore
cannot be treated as a new holdout result.

## Experiment 060: Regularized scope and period slope deviations

Status: scope candidate frozen as V6 score-only challenger; other variants
rejected.

The shared model previously allowed different category intercepts but forced
the same line, market, baseline, and history slopes across scopes and periods.
This experiment added strongly regularized reference-relative deviations.

| Variant | Bets/matches | ROI | Positive windows | Brier |
| --- | ---: | ---: | ---: | ---: |
| Scope deviations | 234/132 | +18.03% | 5/6 | 0.246351 |
| Period deviations | 280/160 | +0.81% | 3/6 | 0.245807 |
| Scope + period deviations | 354/193 | +7.54% | 5/6 | 0.246507 |

Scope-deviation details:

- PnL: `+42.18` units
- Match-clustered 95% interval: `+3.62%` to `+32.14%`
- Raw one-sided p-value: `0.00546`
- 123-search adjusted p-value: `0.672`
- Every leave-one-league and leave-one-window result remained positive
- Corners: `203` bets at `+17.77%`
- Shots on goal: `19` bets at `+12.21%`
- Total shots: `12` bets at `+31.50%`
- Away/total scope: `+27.81% / +24.82%`
- Home scope: `-0.75%`
- Removing `0.10` from every winning decimal price retained `+11.96%`
- Serie A supplied `71.1%` of net PnL, but excluding it retained `+8.29%`

The raw clustered interval is the strongest new historical result, but Brier
is worse than V4 and the experiment-count correction fails. It is frozen only
for untouched score-level forward testing.

Full artifacts:
`data/v2/ev_model/experiment_060_period_scope_interactions/`.

## Experiment 061: Scope-candidate falsification

Status: selection signal survives placebos; production promotion still fails.

The selected rows were compared with random direction and random market
selection while preserving their relevant market strata.

| Placebo | Observed ROI | Null 95% high | One-sided p |
| --- | ---: | ---: | ---: |
| Direction within selected market | +18.03% | +8.52% | 0.00011 |
| Selection within market strata | +18.03% | +7.57% | 0.00008 |
| Selection within league/market strata | +18.03% | +10.42% | 0.00042 |

Restricting exposure to one bet per match produced `132` bets at `+15.48%`,
but its clustered interval widened to `-1.25%` to `+32.01%`. Both policies
still fail the 124-search correction. The placebos support a non-random
historical selection signal; they do not create untouched confirmation.

Full artifacts:
`data/v2/ev_model/experiment_061_scope_interaction_audit/`.

## Experiment 062: Brazil legacy readiness audit

Status: insufficient for model training; OOD block retained.

The read-only `app.unibet-backtest` source contained only:

- `19` Brazilian documents representing `17` unique Unibet events
- Date range `2025-11-22` through `2025-12-04`
- `14` documents verified before kickoff
- `3` documents generated at/after kickoff
- `2` documents without a safe kickoff linkage
- `2,216` primary line rows with actual values, but only `17` independent
  match clusters
- `271` duplicate primary exposures before canonical deduplication

The many line rows are correlated observations from the same small group of
matches and cannot justify a Brazil model. Current Brazilian V3-V6 scores stay
archived for diagnostics but excluded from selection, ROI, CLV, and promotion.

Full report: `docs/brazil-model-readiness-audit.md`.

## Experiment 063: V6 scope-feature ablation

Status: scope signal survives feature removal; no simpler model replaces V6.

The V6 interaction block was retrained with predefined subsets. Thresholds,
scope filters, outer windows, and the base feature contract were unchanged.

| Scope-interaction subset | Bets | ROI | Positive windows | Clustered 95% interval |
| --- | ---: | ---: | ---: | --- |
| Market price only | 208 | +11.43% | 5/6 | crosses zero |
| History levels only | 185 | +9.65% | 5/6 | crosses zero |
| History trends only | 187 | +15.78% | 5/6 | -0.93% to +31.70% |
| Market + history levels | 201 | +15.43% | 5/6 | +0.09% to +30.32% |
| Full V6 scope block | 234 | +18.03% | 5/6 | +3.62% to +32.14% |

All reduced variants improved Brier score relative to full V6 while producing
lower ROI. That divergence is an overfit warning: V6's selection return is
not supported by better global probability calibration. The signal is not
dependent on one feature group, but no ablation is promoted.

Full artifacts:
`data/v2/ev_model/experiment_063_scope_feature_ablations/`.

## Experiment 064: V6 temporal robustness

Status: robust to recency at 90 training days; fails at 60 training days.

All variants used the same fixed test dates from `2026-02-19` through
`2026-05-24`. Only the trailing training window and recency half-life changed.

| Train days | Half-life | Bets | ROI | Positive windows |
| ---: | ---: | ---: | ---: | ---: |
| 60 | 30 | 508 | -4.94% | 3/6 |
| 60 | 45 | 475 | -4.25% | 3/6 |
| 60 | 60 | 450 | -3.32% | 3/6 |
| 90 | 30 | 278 | +13.95% | 5/6 |
| 90 | 45 | 234 | +18.03% | 5/6 |
| 90 | 60 | 223 | +16.00% | 5/6 |

The 90-day signal is stable across recency choices. Its complete reversal
under every 60-day window means the model depends on older observations and
may adapt poorly to regime changes. This is a blocking warning for production
promotion, not a reason to retune on the inspected test window.

Full artifacts:
`data/v2/ev_model/experiment_064_scope_temporal_robustness/`.

## Experiment 065: Strong-regularization control

Status: rejected; stronger shrinkage does not repair the 60-day failure.

The nested regularization grid was extended down to `C=0.001`.

- 60 training days: `229` bets at `-8.93%`, `3/6` positive windows
- 90 training days: `121` bets at `+9.97%`, `5/6` positive windows

Stronger regularization improved Brier score but did not make the short-window
model profitable. The temporal weakness is therefore not explained by a
single overly weak penalty.

Full artifacts:
`data/v2/ev_model/experiment_065_scope_strong_regularization/`.

## Experiment 066: Frozen V6 corner/scope policy audit

Status: strongest historical candidate; frozen score-only before any
in-domain forward settlement.

The existing `7.5%–25%` EV bounds were applied without change to V6 corners in
away and total scope across all periods. The comparison family includes all
`159` model, policy, and threshold variants inspected up to this audit.

- Bets/matches: `156/99`
- PnL/ROI: `+44.70` units / `+28.65%`
- Match-clustered 95% interval: `+11.33%` to `+45.27%`
- Raw one-sided p-value: `0.000130`
- 159-test adjusted p-value: `0.0207`
- Probability positive: `99.93%`
- Every leave-one-league ROI positive; minimum `+17.51%`
- Every leave-one-window ROI positive; minimum `+23.73%`
- ROI after removing `0.10` from every winning price: `+22.05%`

The neighboring threshold profile is not smooth: `5%` and `6.5%` lower bounds
produce `+14.09%` and `+15.84%`, while the fixed `7.5%` bound jumps to
`+28.65%`. That sharpness is a material selection-risk warning. The policy
passes its mechanical historical gate but remains `not_confirmed` because its
outcomes were already inspected.

Full artifacts:
`data/v2/ev_model/experiment_066_v6_corner_scope_thresholds/`.

## Experiment 067: V6 corner/scope negative controls

Status: selection beats generic controls; untouched forward proof still
required.

- Frozen candidate: `156` bets at `+28.65%`
- One highest-EV bet per match: `99` bets at `+30.02%`
- Always over: `-12.50%`
- Always under: `-3.10%`
- Market favorite: `-8.05%`
- Market longshot: `-7.31%`
- Matched-composition random adjusted p-value: `0.00324`
- Random side in the same market adjusted p-value: `0.00324`
- Random market in the same selected match adjusted p-value: `0.00972`

The exact line/side selection contains historical information beyond a
generic corner direction or market effect. These controls expand the
historical search family to `162`; they cannot turn inspected outcomes into a
holdout.

Full artifacts:
`data/v2/ev_model/experiment_067_v6_corner_scope_placebos/`.

## Experiment 068: V6 corner/scope snapshot horizons

Status: required checkpoint coverage is insufficient; research checkpoints
retained.

The exact frozen V6 corner/away+total selections were mapped to the V2
capture windows without changing predictions or selecting horizons by ROI.

- Historical candidate bets: `156`
- Covered by required T-3D/T-2D/T-1D/T-10M windows: `27` (`17.31%`)
- Covered after adding research T-12H/T-2H: `128` (`82.05%`)
- Incremental research-checkpoint coverage: `101` bets
- T-1D historical selections: `0`
- T-10M historical selections: `0`
- T-12H historical selections: `83`
- T-2H historical selections: `18`

The strongest populated buckets were 6-12 hours (`60` bets, `+39.20%`) and
12-18 hours (`23` bets, `+32.43%`). The 36-60 hour bucket lost `-17.84%` over
only `19` bets. These small bucket returns are descriptive, not independent
strategies. The decision concerns capture coverage only: T-12H and T-2H
remain required for research parity, while all original checkpoints stay
active.

The audit script previously treated already-added research checkpoints as
part of the required baseline. That reporting bug was corrected; required and
research windows are now disjoint and regression-tested.

Full artifacts:
`data/v2/ev_model/experiment_068_v6_corner_scope_horizons/`.

## Experiment 069: V6 temporal consensus

Status: rejected; frozen V6 remains unchanged.

The 90-day V6 model was combined with the previously tested 60-day,
45-day-half-life model using four predefined robustness rules. All variants
used the same dates, markets, EV bounds, and corner/away+total filter.

| Variant | Bets | ROI | Positive windows | Brier |
| --- | ---: | ---: | ---: | ---: |
| V6 90-day reference | 156 | +28.65% | 6/6 | 0.246351 |
| 75% 90-day + 25% 60-day | 163 | +21.87% | 6/6 | 0.246744 |
| 50% 90-day + 50% 60-day | 184 | +16.16% | 5/6 | 0.247220 |
| 90-day side + positive 60-day agreement | 154 | +28.81% | 6/6 | unchanged |
| Both models above 7.5% EV | 126 | +27.42% | 5/6 | unchanged |

Both probability blends worsened Brier and ROI. The weak agreement gate
removed only two bets and improved ROI by `0.16` percentage points; its paired
95% difference interval was `-1.95` to `+2.48` points. Requiring both models
above the frozen EV threshold reduced ROI and window stability.

The agreement-zero variant passes a mechanical historical gate after the
expanded 166-test family, but it is statistically indistinguishable from V6
and was created after inspecting V6 history. Extra model complexity is not
accepted without a material paired improvement.

Full artifacts:
`data/v2/ev_model/experiment_069_v6_temporal_consensus/`.

## Experiment 070: Nested count residual and V6 ensemble

Status: rejected; frozen V6 and registry V5 remain unchanged.

This experiment revisited the count-model family without repeating the
leakage and dispersion weaknesses in Experiments 000-003:

- Input was the exact `asof_market_frame.parquet` used by the later
  leakage-safe classifiers.
- Features were selected from an explicit allowlist. Outcomes, settlement,
  ids, timestamps, current-match values, and training weights were not model
  features.
- Every odds snapshot was strictly before kickoff.
- Each outer window used 90 prior days, a 45-day recency half-life, and a
  14-day test.
- The HGB model predicted a log-count residual around Unibet's
  market-implied lambda.
- Negative-binomial dispersion was estimated only from a prior 21-day
  temporal validation block, never from in-sample training residuals.
- The one test window following an empty 21-day match interval reused the
  last earlier validation profile. It did not estimate dispersion from the
  outer training fit.
- Count and V6 covered the same `8,822` side/window keys. There were zero
  missing times, post-kickoff snapshots, duplicate keys, train/test timing
  violations, or settlement mismatches.

Four fixed policies were evaluated. The robustness grid expanded the
conservative historical comparison family from `166` to `210`.

| Policy | Corner away/total bets | ROI | Positive windows | One/match ROI | Full Brier |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frozen V6 reference | 156 | +28.65% | 6/6 | +30.02% | 0.246351 |
| Nested count residual NB | 1,103 | -3.31% | 1/6 | -3.24% | 0.257084 |
| 90% V6 + 10% count | 190 | +14.69% | 6/6 | +17.94% | 0.246362 |
| 75% V6 + 25% count | 345 | +2.50% | 5/6 | +0.71% | 0.246820 |
| V6 gated by positive count-side agreement | 134 | +25.85% | 6/6 | +29.90% | unchanged |

Count alone was negative in five of six windows and materially worse
calibrated than V6. Both probability blends reduced ROI and worsened Brier.
The 10% blend retained a positive `+8.79%` ROI after removing `0.10` from each
winning decimal price, but its clustered interval was `-1.52%` to `+30.34%`
and its paired ROI difference versus V6 was strictly negative:
`-22.84` to `-5.58` percentage points.

The agreement gate was the strongest count-assisted rule:

- `134` bets across `87` matches
- `+34.64` units and `+25.85%` ROI
- clustered 95% interval `+7.38%` to `+43.89%`
- all leave-one-league and leave-one-window results positive
- `+19.43%` ROI after the `0.10` absolute decimal-price stress

It still failed. Its 210-test adjusted p-value was `0.454`, and it was worse
than frozen V6 by `2.80` ROI points. The paired 95% difference interval was
`-8.37` to `+2.97` points, so count agreement did not add proven information.

Conclusion: a correctly timed and validated count distribution does not find
the historical edge. It mostly pulls V6 toward weaker and less calibrated
probabilities. No count policy, blend, segment, artifact, or registry entry is
retained. The negative result is permanent evidence against adding this model
family merely because count models look natural for football statistics.

Full artifacts:
`data/v2/ev_model/experiment_070_nested_count_ensemble/`.

## Experiment 071: Snapshot market movement

Status: rejected; frozen V6 and registry V5 remain unchanged.

The historical raw snapshot stream was used to reconstruct the balanced
canonical market independently at every saved timestamp. Movement features
were calculated only from observations no later than each modeling row's
stored odds time.

Source and timing audit:

- Raw snapshot rows: `981,400`
- Unambiguous valid price rows: `857,718`
- Canonical market observations: `93,086`
- Modeling rows with any snapshot history: `13,304/14,033`
- Modeling rows with at least two observations: `12,053`
- Rows with aligned and usable movement: `11,965` (`85.26%`)
- Future observations detected and excluded: `1,198`
- Future observations used: `0`
- V6/movement prediction-universe match: `8,822/8,822`
- Duplicate prediction keys, forbidden features, and train/test timing
  violations: `0`

The builder excluded `1,330` ambiguous duplicate line/snapshot prices. It also
left movement deltas missing when the reconstructed current canonical price
did not align with the historical model row. Count, elapsed time, line,
probability, market-lambda, and overround changes were transformed with
outcome-independent signed `log1p`, preventing a handful of raw-feed
extremes from dominating the logistic model.

The exact V6 scope-interaction architecture was retrained with the ten
movement features. Two fixed probability blends and one agreement gate were
also tested. The conservative comparison family increased from `210` to
`254`.

| Policy | Corner away/total bets | ROI | Positive windows | One/match ROI | Full Brier |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frozen V6 reference | 156 | +28.65% | 6/6 | +30.02% | 0.246351 |
| V6 architecture + movement | 185 | +13.98% | 5/6 | +20.09% | 0.246631 |
| 90% V6 + 10% movement | 146 | +29.03% | 6/6 | +29.54% | 0.246293 |
| 75% V6 + 25% movement | 136 | +24.62% | 5/6 | +22.92% | 0.246241 |
| V6 gated by positive movement agreement | 141 | +25.73% | 6/6 | +29.69% | unchanged |

Movement alone worsened Brier and lost `14.67` ROI points versus V6. The 25%
blend improved Brier but reduced betting performance. The agreement rule
removed 15 V6 selections without improving the result.

The 10% blend was the only potentially useful diagnostic:

- `146` bets across `96` matches
- `+42.39` units and `+29.03%` ROI
- clustered 95% interval `+11.47%` to `+45.83%`
- every leave-one-league/window ROI positive
- `+22.39%` ROI after removing `0.10` from every winning decimal price
- full-universe Brier improvement `0.000063`

It still failed the predeclared retention gate. `142/146` selections were
already V6 selections. The observed paired ROI improvement was only `+0.38`
points with a `-5.27` to `+6.46` interval and only `54.1%` bootstrap
probability of superiority. Its 254-test adjusted p-value was `0.066`.

Conclusion: snapshot movement contains a small amount of probability
information, but this experiment does not prove that it adds betting edge
beyond V6. No movement policy or artifact is promoted. A subsequent
prequential blend-weight test may use only earlier out-of-sample windows; the
fixed 10% result cannot be relabeled as untouched evidence.

Full artifacts:
`data/v2/ev_model/experiment_071_snapshot_movement/`.

## Experiment 072: Prequential movement weight

Status: rejected; frozen V6 and registry V5 remain unchanged.

To test whether Experiment 071's fixed 10% movement weight could have been
chosen before seeing each result, a prequential blender considered movement
weights `0%`, `10%`, `25%`, `50%`, and `100%`. For every outer test window,
the weight minimized Brier over completed earlier outer windows only. The
first window used 0% movement. No current or future-window outcome entered a
decision.

Selected movement weights by test start:

| Test start | Weight | Prior markets |
| --- | ---: | ---: |
| 2026-02-19 | 0% | 0 |
| 2026-03-05 | 50% | 1,639 |
| 2026-03-19 | 10% | 2,701 |
| 2026-04-02 | 50% | 3,408 |
| 2026-04-30 | 50% | 3,838 |
| 2026-05-14 | 100% | 4,543 |

The choices were temporally valid but did not generalize:

| Policy | Markets | Brier | Corner away/total bets | ROI | Positive windows |
| --- | ---: | ---: | ---: | ---: | ---: |
| Prequential, cold reference | 5,458 | 0.246832 | 179 | +15.82% | 5/6 |
| V6 reference | 5,458 | 0.246351 | 156 | +28.65% | 6/6 |
| Prequential, first-window abstain | 3,819 | 0.248085 | 145 | +18.59% | 4/5 |
| Same-window V6 reference | 3,819 | 0.247398 | 122 | +35.53% | 5/5 |

The all-window prequential policy was `12.84` ROI points worse than V6 with a
paired 95% difference interval of `-24.79` to `-1.29`. Cold abstention was
`16.94` points worse with an interval of `-31.89` to `-2.28`. Both variants
worsened Brier. The first-window-abstain candidate had a positive standalone
cluster interval, but that is irrelevant: it was materially inferior to V6 on
the same windows and failed the 282-test correction.

Conclusion: the fixed 10% result from Experiment 071 was not a stable
prequentially selectable blend. Adaptive weighting magnified movement noise
and is permanently rejected for this dataset.

Full artifacts:
`data/v2/ev_model/experiment_072_prequential_movement_blend/`.

## Experiment 073: Alternate-line ladder consensus

Status: rejected; frozen V6 and registry V5 remain unchanged.

This experiment used every simultaneous Kambi alternate line rather than only
the canonical line. The current line was removed before calculating the
consensus, so the feature set measured independent ladder information:
other-line implied-lambda median and dispersion, neighbor probability
residual, monotonicity, line rank, span, and overround.

Coverage and leakage audit:

- Raw snapshot rows: `981,400`
- Unambiguous line points after conflict exclusion: `488,089`
- Modeling rows with a snapshot ladder: `13,304/14,033`
- Exact current line/price alignment: `13,294`
- Usable leave-current-line-out ladders: `12,445` (`88.68%`)
- Future snapshot ladders excluded/used: `1,198/0`
- V6/ladder prediction universe: `8,822/8,822`
- Duplicate prediction keys and train/test timing violations: `0`

| Policy | Corner away/total bets | ROI | Positive windows | One/match ROI | Full Brier |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frozen V6 reference | 156 | +28.65% | 6/6 | +30.02% | 0.246351 |
| V6 architecture + ladder | 167 | +15.90% | 4/6 | +18.26% | 0.246333 |
| 90% V6 + 10% ladder | 148 | +31.33% | 6/6 | +30.59% | 0.246318 |
| 75% V6 + 25% ladder | 151 | +27.77% | 6/6 | +28.04% | 0.246282 |
| V6 gated by positive ladder agreement | 155 | +29.48% | 6/6 | +31.35% | unchanged |

The 10% blend passed its standalone historical gate even after increasing the
comparison family to `326`:

- `148` bets across `97` matches
- `+46.37` units and `+31.33%` ROI
- clustered 95% interval `+13.92%` to `+47.62%`
- 326-test adjusted p-value `0.0163`
- every leave-one-league/window result positive
- `+24.57%` ROI after the `0.10` decimal-price stress

It nevertheless failed the predeclared incremental gate. `147/148` bets were
already V6 bets; it added one and removed nine. Its paired improvement was
`+2.68` ROI points with a `-2.24` to `+8.13` interval and only `84.2%`
bootstrap probability of superiority. The agreement gate simply removed one
V6 loss and was not independent evidence.

Conclusion: the alternate-line ladder improves calibration and can make the
already selected V6 sample look slightly better, but the historical record
does not prove incremental edge. It is not promoted from this inspected
fixed-weight result.

Full artifacts:
`data/v2/ev_model/experiment_073_snapshot_ladder/`.

## Experiment 074: Prequential ladder weight

Status: rejected; frozen V6 and registry V5 remain unchanged.

The same prior-window-only blend selector from Experiment 072 was applied to
the ladder challenger. Selected ladder weights were:

`0%, 10%, 0%, 0%, 25%, 50%`

This sequence used zero current/future-window outcomes and improved Brier:

- All-window Brier: `0.246278` versus V6 `0.246351`
- Cold-abstain Brier: `0.247293` versus V6 `0.247398`

But the betting result did not improve:

| Policy | Bets | ROI | Positive windows | One/match ROI |
| --- | ---: | ---: | ---: | ---: |
| Prequential ladder, cold reference | 157 | +25.45% | 6/6 | +28.37% |
| V6 reference | 156 | +28.65% | 6/6 | +30.02% |
| Prequential ladder, first-window abstain | 123 | +31.39% | 5/5 | +34.57% |
| Same-window V6 reference | 122 | +35.53% | 5/5 | higher |

The all-window paired difference was `-3.20` points with a `-9.40` to `+2.94`
interval. Cold abstention was `-4.14` points with a `-12.35` to `+3.96`
interval. The latter passed a standalone 354-test gate, but it remained worse
than V6 on the exact same dates and cannot be retained as an improvement.

Conclusion: ladder information modestly improves probability calibration but
does not improve the V6 betting rule when its weight is selected using only
past data. The fixed 10% ladder result from Experiment 073 is therefore
rejected rather than frozen after inspection.

Full artifacts:
`data/v2/ev_model/experiment_074_prequential_ladder_blend/`.

## Experiment 075: Combined market microstructure

Status: rejected; frozen V6 and registry V5 remain unchanged.

Movement and alternate-line ladder features were rebuilt independently from
all `981,400` raw historical snapshot rows before the models ran. Both rebuilt
feature matrices matched their cached `14,033`-row artifacts, all four
prediction universes matched exactly at `8,822` rows, and the audit found:

- Duplicate prediction keys: `0`
- Future snapshot features used: `0`
- Train end at or after the test match: `0`

Four predeclared variants were tested:

| Policy | Bets | ROI | Positive windows | Brier |
| --- | ---: | ---: | ---: | ---: |
| Full V6 + movement + ladder feature model | 198 | +3.39% | 5/6 | 0.246923 |
| 90% V6 / 5% movement / 5% ladder | 146 | +31.97% | 6/6 | 0.246303 |
| 80% V6 / 10% movement / 10% ladder | 144 | +29.56% | 6/6 | 0.246261 |
| V6 gated by positive agreement from both | 141 | +25.73% | 6/6 | 0.246351 |

The 90/5/5 blend passed its standalone 398-test historical gate:

- Clustered 95% interval: `+14.43%` to `+48.52%`
- Multiple-comparison adjusted p-value: `0.00796`
- One bet per match: `97` bets at `+32.62%`
- 0.10 decimal price haircut: `+25.18%`
- Every leave-one-league and leave-one-window result remained positive

It did not prove incremental edge. `145/146` selections overlapped V6, and the
paired improvement was `+3.31` ROI points with a `-1.63` to `+9.01` interval.
The probability of superiority was `89.4%`, below the retention requirement.
The 80/10/10 and dual-agreement variants also had paired intervals crossing
zero. The full combined feature model materially worsened both calibration and
ROI.

Conclusion: a small symmetric microstructure blend is a useful calibration
shadow, but the inspected history cannot distinguish its betting return from
V6 selection noise. It is not added to the immutable forward registry.

Full artifacts:
`data/v2/ev_model/experiment_075_combined_microstructure/`.

## Experiment 076: Prequential combined microstructure shrinkage

Status: rejected; frozen V6 and registry V5 remain unchanged.

The Experiment 075 90/5/5 composite was treated as one challenger. For every
outer window, the blend moved `0%`, `10%`, `25%`, `50%`, or `100%` of the way
from V6 toward that composite using Brier from completed earlier windows only.
This kept the effective movement and ladder weights between `0%` and `5%`
each, rather than opening another broad historical weight search.

The first window used V6 as a cold start. Every later window selected the full
90/5/5 composite:

`0%, 100%, 100%, 100%, 100%, 100%`

Timing audit:

- Future-window outcomes used: `0`
- Prior-history end at or after the current window: `0`

Results:

| Policy | Bets | ROI | Positive windows | Brier |
| --- | ---: | ---: | ---: | ---: |
| Prequential composite, cold V6 | 147 | +30.91% | 6/6 | 0.246312 |
| V6 reference | 156 | +28.65% | 6/6 | 0.246351 |
| Prequential composite, first window omitted | 113 | +39.02% | 5/5 | 0.247342 |
| Same-window V6 reference | 122 | +35.53% | 5/5 | 0.247398 |

The all-window paired improvement was `+2.26` points with a `-2.08` to `+7.35`
interval. First-window abstention improved by `+3.48` points with a `-2.11`
to `+10.06` interval. Both standalone policies passed their historical
falsification gates after a 426-test correction, but neither proved a positive
incremental return over V6.

Conclusion: the small calibration gain persists when the weight is chosen
only from past windows, but its betting improvement remains statistically
indistinguishable from zero. This is the final historical Kambi
microstructure test; registry V5 remains unchanged.

Full artifacts:
`data/v2/ev_model/experiment_076_prequential_combined_microstructure/`.

## Experiment 077: Exact-as-of nonlinear HGB challengers

Status: rejected; frozen V6 and registry V5 remain unchanged.

The existing fixed `hgb_market` and `market_residual_hgb` implementations were
rerun on the corrected V6 feature contract. Both used:

- The exact `14,033`-row snapshot-as-of market frame
- V6's sixteen deterministic scope-deviation features
- A 90-day rolling training window
- A 45-day recency half-life
- The same six outer test windows and `8,822` side predictions as V6
- The unchanged 7.5%-25% EV policy

Audit result:

- Prediction-universe mismatches: `0`
- Duplicate prediction keys: `0`
- Forbidden outcome features used: `0`
- Missing snapshot or kickoff times: `0`
- Snapshots at or after kickoff: `0`
- Train end at or after test match: `0`

Both nonlinear models failed decisively:

| Model | Brier | Corner away/total bets | ROI | Positive windows |
| --- | ---: | ---: | ---: | ---: |
| V6 reference | 0.246351 | 156 | +28.65% | 6/6 |
| HGB classifier | 0.248933 | 424 | -8.42% | 2/6 |
| Market-residual HGB | 0.247839 | 275 | -12.20% | 1/6 |

HGB's paired ROI difference versus V6 was `-37.08` points with a `-55.27` to
`-18.61` interval. Residual HGB was `-40.85` points worse with a `-59.96` to
`-21.52` interval. Both also had negative one-bet-per-match and price-stress
results.

The only positive post-hoc primary-stat slice was total shots:

- HGB: `27` bets at `+9.59%`, only `4/5` positive windows
- Residual HGB: `28` bets at `+5.39%`, only `3/4` positive windows

Those samples are small, unstable, and were found after opening all outcomes.
They are documented as rejected diagnostics, not new total-shots policies.

Conclusion: nonlinear boosting on the final leakage-safe feature contract is
materially worse than regularized logistic V6. “More ML” does not repair the
probability or selection problem. The conservative historical comparison
family is now `454`.

Full artifacts:
`data/v2/ev_model/experiment_077_exact_asof_hgb/`.

## Current recommendation after Experiment 077

The recommended historical +EV candidate is:

`v6_scope_interaction_corners_away_total_primary_challenger`

Its immutable policy is:

- Model: `ev_scope_interaction_recency45_asof_capped_v6_shadow`
- Market: corners only
- Scope: away team or match total
- Period: ALL, 1ST, or 2ND
- Model EV: strictly above `7.5%` and below `25%`
- Training: rolling 90 days with a 45-day recency half-life
- Exposure: one side per match/stat/period/scope/line market
- Domain: only leagues present in the serialized training manifest

Historical evidence is `156` bets across `99` matches at `+28.65%` ROI, with
a match-clustered 95% interval of `+11.33%` to `+45.27%`. One bet per match
returned `+30.02%`, a 0.10 decimal price haircut retained `+22.05%`, and every
leave-one-league and leave-one-window result remained positive.

The 90/5/5 V6/movement/ladder blend is retained only as a calibration shadow.
It has slightly better Brier and higher descriptive ROI, but its paired
incremental interval crosses zero. It must not replace the exact registered
V6 policy from inspected outcomes.

This is the end of model selection on the current November-May history. Count
residuals, nonlinear HGB classifiers, temporal windows, regularization,
calibration, stat pooling, league transfer, line history, snapshot movement,
alternate-line ladders, fixed ensembles, agreement gates, and prequential
selectors have all been tested. Further filtering or weight tuning on the same
outcomes would increase selection bias without adding independent evidence.

The remaining requirement is untouched in-domain forward proof. Brazilian
scores are outside the serialized training domain and are correctly excluded.
Until new pre-kickoff predictions settle in one of the six supported leagues,
the honest status is `historically_positive_not_forward_confirmed`, not
“proven +EV”.

## Frozen shadow candidates

The primary model for forward testing remains V3:

- Probability model: regularized logistic regression
- Training history: rolling 90 days
- Recency weighting: 45-day half-life
- Probability calibration: none
- Minimum model EV: strictly greater than 7.5%
- Maximum model EV: strictly less than 25%
- Stake in evaluation: flat one unit
- Exposure: at most one side per match/stat/period/scope market
- Targets: corners, shots, and shots on target

Inputs are limited to prematch line/odds/market features, categorical
league/stat/period/scope, and shifted rolling team histories for the target
stat over 3/5/10/20 matches. Each history value must have been available before
the exact odds snapshot, using a three-hour post-kickoff availability buffer.
Current-match outcomes, current-match team values, CLV, closing prices, and
unversioned Opta data are excluded.

For half-point lines:

`EV = predicted_win_probability * decimal_odds - 1`

The candidate must run in shadow mode until it accumulates new untouched
forward bets with complete closing-line coverage. It is not approved for a
claim of proven +EV or real-money staking.

V4 reuses the exact same leakage-safe feature contract and EV policy but
selects logistic regularization through the nested temporal procedure from
Experiment 037. It is intentionally configured as `score_only`: it archives
probabilities and EV for every side but cannot create `forward_bets`. V3 and V4
can therefore be compared on the same untouched matches without duplicate
financial exposure or policy drift.

V5 is a fixed `75% V3 + 25% V4` probability ensemble. It uses the same feature,
timing, domain, and EV contracts and is also hard-restricted to `score_only`.
It remains the broad low-variance challenger.

V6 is frozen as:

`ev_scope_interaction_recency45_asof_capped_v6_shadow`

It reuses V4's exact as-of compact feature contract and nested temporal
regularization. At runtime it adds sixteen deterministic scope-interaction
features: home and away deviations for line, market probability, market
lambda, baseline lambda, 10-match role/all expected values, and role/all
trends. Total scope remains the reference relationship. V6 is `score_only`;
it cannot create `forward_bets`.

The exact V6 corner/away+total policy is frozen in
`score_policy_registry_v5.json` as the strongest historical challenger. Its
EV bounds and filters cannot change after forward outcomes arrive. V6's
60-day training failure and threshold sensitivity prevent promotion from
historical results alone.

## First immutable V2 forward freeze

On `2026-07-29T23:53:20Z`, job run
`5fe7ff76f4174ce38c492840214425b0` froze the first predictions from
`ev_logistic_recency45_asof_v2`:

- Future target matches with odds: `4`
- Canonical markets scored: `60`
- Selections above 7.5% model EV: `8`
- Matches with selections: `3`
- Target outcome rows read before prediction persistence: `0`
- Predictions created before kickoff: `8/8`
- Odds snapshots before kickoff: `8/8`
- Prediction rows containing outcomes: `0`

An immediate idempotency rerun produced `0` inserts, `8` existing rows, and
`0` conflicts. These rows are stored in `forward_bets` using immutable
prediction fingerprints. They must only be settled after canonical results and
team statistics are available.

### Timing-integrity correction

A stricter audit on `2026-07-30` compared each odds snapshot with both kickoff
and the real prediction creation time. It found that a manual production test
had previously persisted snapshots with a simulated future `--now` value.
Therefore:

- Frozen rows: `8`
- Valid rows with `odds_snapshot_time <= prediction_created_at < kickoff`: `5`
- Invalid rows with a snapshot timestamp after prediction creation: `3`
- Affected match: `sofascore:15235418`
- Valid matches represented by the five rows: `2`

The three invalid immutable predictions remain stored for auditability but are
excluded from settlement performance, ROI, CLV, and promotion evidence. Only
the five valid rows count as V2 forward evidence. The 497 derived snapshots
created by four simulated capture runs were marked
`invalid_for_model=true`; raw Kambi payloads were not changed. A repeat repair
run changed zero rows, proving idempotence. The repair also reset `444`
affected CLV rows to `missing_closing_line` instead of retaining values derived
from invalid closing observations.

Production capture and scoring jobs now reject `--now` unless `--dry-run` is
also set. Checkpoint deduplication ignores invalid snapshots, and forward
scoring requires the source snapshot to exist no later than the actual
prediction creation time.

The valid rows remain V2 evidence and are not relabeled as V3. Immutable model
identity is preserved.

## First immutable all-side score archive

V3 policy research previously depended on selected historical bets. To compare
V3 with future policy challengers on exactly the same untouched matches,
forward scoring now persists every modeled prematch side before selection in
`ev_model_scores`. `forward_bets` remains the immutable selected-bet ledger.

First live archive run on `2026-07-30`:

- Future matches scored: `2`
- Canonical markets: `30`
- Over/under side scores archived: `48`
- V3-eligible selections before match-level freeze dedupe: `6`
- New V3 bets: `0`, because both matches already had valid frozen predictions
- Target outcome rows read: `0`
- Timing violations: `0`
- Outcome mutation rows: `0`
- Duplicate score keys: `0`
- Fingerprint mismatches: `0`

The immediate rerun inserted `0`, recognized `48` existing scores, and found
`0` conflicts. This proves score persistence is idempotent. The archive does
not prove V3 is profitable; it creates the untouched evidence needed to test
V3 and the nested market-shrinkage challenger without post-selection.

## First V4 score-only archive and policy comparison

The nested-regularization artifact is frozen as:

`ev_nested_logistic_recency45_asof_capped_v4_shadow`

Its manifest hard-requires `--score-only`. A live invocation without that flag
fails before persistence. The first live run and immediate rerun produced:

- V4 scores inserted: `48`
- V4 scores on rerun: `48` existing, `0` conflicts
- V4 forward bets created: `0`
- Valid score timing: `48/48`
- Outcome, duplicate-key, and fingerprint violations: `0`

The immutable score evaluator currently sees `30` common markets:

- V3: `48` scores and `6` policy-eligible sides across `2` matches
- V4: `48` scores and `1` policy-eligible side across `1` match
- Settled selections: `0` for both models

The evaluator freezes the first score batch with an eligible side per match
and ignores later batches for policy selection. All current selections are
pending, so no forward ROI, confidence interval, or winner can yet be
reported.

## First V5 score-only archive

V5 is frozen as:

`ev_ensemble_v3_75_v4_25_shadow`

Its first write and immediate rerun produced:

- Scores inserted: `48`
- Existing scores on rerun: `48`
- Conflicts: `0`
- Forward bets created: `0`
- Valid score timing and fingerprints: `48/48`
- Outcome fields read: `0`
- In-domain scores: `0`
- OOD scores retained for diagnostics: `48`

Registry V3 contains `14` forward policies and has fingerprint
`bb90eee37081e96c236efb6c22de2ff96c6e85859cd6d1e3571d4245c6e1e4f0`.
The four V5 policies were registered before any in-domain V5 outcome. Current
Brazilian rows cannot contribute to ROI, CLV, or promotion.

## Reproduction

Rebuild the selected walk-forward experiment:

```powershell
python scripts\offline_v2\run_ev_market_classifier_experiments.py `
  --offline-v1-dir C:\dev\ullebets-prod\data\derived\offline_v1 `
  --output-dir data\v2\ev_model\experiment_031_asof_snapshot_recency45_full `
  --feature-set compact `
  --train-window-days 90 `
  --recency-half-life-days 45 `
  --evaluation-end-date 2026-05-24 `
  --as-of-snapshot-features `
  --history-availability-buffer-hours 3
```

Rebuild the frozen-candidate audit:

```powershell
python scripts\offline_v2\audit_ev_candidate.py `
  --offline-v1-dir C:\dev\ullebets-prod\data\derived\offline_v1 `
  --predictions data\v2\ev_model\experiment_031_asof_snapshot_recency45_full\predictions.parquet `
  --output-dir data\v2\ev_model\candidate_031_asof_snapshot `
  --model-name logistic_market `
  --minimum-ev 0.075 `
  --maximum-ev 0.25 `
  --history-availability-buffer-hours 3
```

Train the serialized shadow artifact:

```powershell
python scripts\offline_v2\train_ev_shadow_candidate.py `
  --offline-v1-dir C:\dev\ullebets-prod\data\derived\offline_v1 `
  --output-dir data\v2\ev_model\shadow_candidate_asof_capped_v3 `
  --candidate-audit data\v2\ev_model\candidate_032_asof_capped\candidate_audit.json `
  --robustness-audit data\v2\ev_model\candidate_032_asof_capped\robustness\robustness_audit.json `
  --history-availability-buffer-hours 3
```

Freeze new V2 predictions before kickoff:

```powershell
python scripts\forward_v2\score_ev_shadow_model.py --repo-root .
```

Archive V4 scores without creating bets:

```powershell
python scripts\forward_v2\score_ev_shadow_model.py `
  --repo-root . `
  --artifact models\ev\ev_nested_logistic_recency45_asof_capped_v4_shadow\ev_nested_logistic_recency45_asof_capped_v4_shadow.joblib `
  --manifest models\ev\ev_nested_logistic_recency45_asof_capped_v4_shadow\model_manifest.json `
  --score-only
```

Evaluate V3 and V4 from immutable scores:

```powershell
python scripts\forward_v2\evaluate_ev_score_archive.py --repo-root .
```

Rebuild the candidate falsification report:

```powershell
python scripts\offline_v2\audit_ev_candidate_falsification.py
```

Rebuild the complete registered-policy diagnostic:

```powershell
python scripts\offline_v2\audit_ev_registered_policies.py
```

Rebuild the prequential router audit:

```powershell
python scripts\offline_v2\run_ev_prequential_scope_router.py
```

Rebuild the exact scope-identity placebo:

```powershell
python scripts\offline_v2\audit_ev_scope_identity_placebo.py
```

Rebuild V3/V4 model attribution:

```powershell
python scripts\offline_v2\audit_ev_v3_v4_model_attribution.py
```

Rebuild V4 threshold sensitivity:

```powershell
python scripts\offline_v2\audit_ev_v4_policy_thresholds.py
```

Rebuild V4 selection negative controls:

```powershell
python scripts\offline_v2\audit_ev_v4_selection_placebos.py
```

Rebuild Experiments 046-054 and the V5 artifact:

```powershell
python scripts\offline_v2\run_ev_candidate_extension_experiments.py
python scripts\offline_v2\run_ev_asof_context_experiment.py
python scripts\offline_v2\build_ev_v3_v4_ensemble_candidate.py
```

Rebuild Experiments 057-061 and the V6 artifact:

```powershell
python scripts\offline_v2\run_ev_partial_pooling_experiment.py
python scripts\offline_v2\run_ev_stat_interaction_experiment.py
python scripts\offline_v2\run_ev_period_scope_interaction_experiment.py
python scripts\offline_v2\audit_ev_scope_interaction_candidate.py
python scripts\offline_v2\train_ev_scope_interaction_candidate.py
```

Rebuild Experiments 063-067:

```powershell
python scripts\offline_v2\run_ev_scope_interaction_ablation.py
python scripts\offline_v2\run_ev_scope_temporal_robustness.py
python scripts\offline_v2\run_ev_scope_strong_regularization.py
python scripts\offline_v2\audit_ev_v4_policy_thresholds.py `
  --v4-predictions data\v2\ev_model\experiment_060_period_scope_interactions\scope_deviations\predictions.parquet `
  --output-dir data\v2\ev_model\experiment_066_v6_corner_scope_thresholds `
  --prior-comparison-family 135
python scripts\offline_v2\audit_ev_v4_selection_placebos.py `
  --v4-predictions data\v2\ev_model\experiment_060_period_scope_interactions\scope_deviations\predictions.parquet `
  --v4-selections data\v2\ev_model\experiment_060_period_scope_interactions\scope_deviations\exact_policy_selections.parquet `
  --output-dir data\v2\ev_model\experiment_067_v6_corner_scope_placebos `
  --prior-comparison-family 159 `
  --candidate-label v6_scope_interaction_corners_away_total
```

Rebuild Experiments 068-069:

```powershell
python scripts\offline_v2\audit_ev_snapshot_horizons.py `
  --selections data\v2\ev_model\experiment_060_period_scope_interactions\scope_deviations\exact_policy_selections.parquet `
  --output-dir data\v2\ev_model\experiment_068_v6_corner_scope_horizons `
  --stat-key cornerKicks `
  --scope away `
  --scope total
python scripts\offline_v2\run_ev_scope_temporal_consensus.py
```

Rebuild Experiment 070:

```powershell
python scripts\offline_v2\run_ev_nested_count_ensemble.py
```

Rebuild Experiment 071:

```powershell
python scripts\offline_v2\run_ev_snapshot_movement_experiment.py
```

Rebuild Experiment 072:

```powershell
python scripts\offline_v2\run_ev_prequential_movement_blend.py
```

Rebuild Experiments 073-074:

```powershell
python scripts\offline_v2\run_ev_snapshot_ladder_experiment.py
python scripts\offline_v2\run_ev_prequential_movement_blend.py `
  --challenger-predictions data\v2\ev_model\experiment_073_snapshot_ladder\v6_scope_ladder_features\predictions.parquet `
  --challenger-label ladder `
  --experiment-id 074_prequential_ladder_blend `
  --prior-historical-family-size 326 `
  --output-dir data\v2\ev_model\experiment_074_prequential_ladder_blend
```

Rebuild Experiments 075-076:

```powershell
python scripts\offline_v2\run_ev_combined_microstructure_experiment.py
python scripts\offline_v2\run_ev_prequential_movement_blend.py `
  --challenger-predictions data\v2\ev_model\experiment_075_combined_microstructure\v6_microstructure_ensemble_90_5_5\predictions.parquet `
  --challenger-label dual_microstructure_90_5_5 `
  --experiment-id 076_prequential_combined_microstructure `
  --prior-historical-family-size 398 `
  --output-dir data\v2\ev_model\experiment_076_prequential_combined_microstructure
```

Rebuild Experiment 077:

```powershell
python scripts\offline_v2\run_ev_exact_asof_hgb_challenger.py
```

Archive V6 score-only predictions:

```powershell
python scripts\forward_v2\score_ev_shadow_model.py `
  --repo-root . `
  --artifact models\ev\ev_scope_interaction_recency45_asof_capped_v6_shadow\ev_scope_interaction_recency45_asof_capped_v6_shadow.joblib `
  --manifest models\ev\ev_scope_interaction_recency45_asof_capped_v6_shadow\model_manifest.json `
  --score-only
```

Verification:

```powershell
python -m pytest tests\v2 -q
python -m compileall -q src\ullebets_v2\ev_model scripts\offline_v2
```

Do not repeat model/threshold selection on the November-May dataset and call
the result a new holdout. That history has been inspected. The next valid
confirmatory evidence must come from new forward predictions saved before
kickoff.

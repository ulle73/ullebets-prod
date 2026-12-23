# Ullebets app readiness checklist

Last updated: 2026-12-23

Overall status: **NOT READY FOR COMPLETE PRODUCTION USE**

2026-12-21 verification of Dec 20 supersedes earlier same-day counts.

- [x] [139](ev-model-experiments.md) reproduced the actual inputs
  of 1,701 shot price forecasts. Comparable V2 histories were older.
- [x] [138](ev-model-experiments.md) separated opening timing and
  league mix. Only 136 V2 graded fixtures had joint support.
- [x] [137](ev-model-experiments.md) attributed opening shot Brier
  gains. Better average probability calibration alone did not yield EV.
- [x] [136](ev-model-experiments.md) earlier season challenge completed.
  All five rejected. [AI handoff](AI-HANDOFF.md) records remaining work.
- [x] Verified raw mapping and scores on five new T_MINUS_3D receipts.
- [x] [135](ev-model-experiments.md) compared joint thresholds on
  264 matches. No model passed at 164 graded fixtures per market.
- [x] [134](ev-model-experiments.md) tested 15 count distributions
  against the market. Lower parameter uncertainty did not qualify a model.
- [x] [133](ev-model-experiments.md) verified parameter sensitivity
  for 723 unchanged choices. Zero remained positive under stress.
- [x] [132](ev-model-experiments.md) tested schedule matching in two
  periods. No model retained. V2 suite passed 834 tests.
- [x] [131](ev-model-experiments.md) verified 3,309 shot clocks and
  tested fast repeat attempts. No market passed the historical screen.
- [x] [130](ev-model-experiments.md) tested price-conditioned excess
  variation in five markets across two periods. All ten failed.
- [x] [129](ev-model-experiments.md) tested relative quote change
  times on all three regulation markets. No model retained.
- [x] Completed [126–128](ev-model-experiments.md). Verified the
  paired shot difference and simultaneous corner prices. No adaptive
  mixture passed in either period. No change to production selection.
- [x] Verified 15 Kambi criterion IDs and event orientation for
  regulation markets. Verified another 161 mislabelled snapshots
  on ten matches against complete raw responses. See [source audit](v2-backend-verification-status.md).
- [x] [124](ev-model-experiments.md) separated minute intervals from
  match and half markets. Verified 1,949 historical source exclusions
  and rebuilt derived comparison data without changing locked grades.
- [x] Confirmed fresh live corner prices, correct scope and adaptive
  EV for 16541571 on 4f24663. Public comparison_v3 verified.
- [x] Verified the first prospective 097 shots-on-goal prices and
  references in 16363733. [125](ev-model-experiments.md) failed all four historical screens.
- [ ] Confirm fresh total shots, later distinct capture and exact T-10
  matching on new settlements. Historical joint coverage remains low.
- [x] [123](ev-model-experiments.md) isolated training receipt
  frequency. No improvement over price across the five targets.
  Positive forward EV remains unproven.
- [x] [122](ev-model-experiments.md) reconciled first and later
  choices without refitting. All ten timing groups had worse
  Brier than price. No additional policy approved.
- [x] [121](ev-model-experiments.md) bounded missing returns and
  tested transfer on older fixtures. All five markets lost on both
  history horizons. A stable advantage remains unproven.
- [x] [120](ev-model-experiments.md) checked current team history for
  15 upcoming fixtures and compared two memory horizons. No market
  beat price on Brier. No approval.
- [x] [119](ev-model-experiments.md) compared actual counts and binary
  outcomes on 11,627 prices. None of five tests passed the offline
  screen. No new model qualifies for deployment.
- [x] [118](ev-model-experiments.md) verified the new 097 shot pair.
  Two fixtures contribute all total-shot training weight. Forward
  probability quality and opportunity frequency remain unproven.
- [x] [117](ev-model-experiments.md) compared the same first quote
  window in V1 and V2. No target passed the screen.
- [x] [Source revisions](v2-backend-verification-status.md) retained
  844 frozen shot rows and allowed V2 settlement to finish all five
  scopes. Three existing fixtures passed current receipt validation.
- [x] Hosted 51083178787 completed and reported the held market.
  All 9,567 original result fingerprints remained identical.
- [x] [116](ev-model-experiments.md) measured opening times and
  contributions of repeated prices without changing selections.
- [x] [115](ev-model-experiments.md) measured fixture load against
  both price universes. No market passed the two-period check.
- [x] [Hosted 51024818972](v2-backend-verification-status.md)
  persisted four market breakdowns. Local recent-grade evidence
  check found 20 older fixtures with mismatched receipt times.
- [ ] Confirm the first new automated grade passes the recent raw
  evidence check and matches the actual team and period.
- [x] [114](ev-model-experiments.md) measured the impact of all
  missing grades without imputation. No 112 closing pair had a grade.
- [x] [113](ev-model-experiments.md) challenged 105 and 112 on
  earlier disjoint games. Neither reproduced the on-target returns.
- [x] [112](ev-model-experiments.md) checked count dispersion on
  rolling archive forecasts. No target passed the historical screen.
- [x] Local forward evaluation separates shot categories and corner periods.
  All four pooled reports matched prior values.
- [x] [111](ev-model-experiments.md) verified fixed-player repricing.
  Both shot models lost to the anchor price and its movement control.
- [x] [110](ev-model-experiments.md) tested relative ranking.
  Shots-on-goal Brier worsened against the pointwise control.
- [x] [109](ev-model-experiments.md) verified the contribution of
  changed choices. All three week-based ROI intervals include zero.
- [x] [108](ev-model-experiments.md) measured the sensitivity of
  105 to missing recent form. No demonstrated improvement in Brier.
- [x] [107](ev-model-experiments.md) verified 21 previously absent
  A-League fixtures. All 32 teams in the upcoming eight-day window
  had a detailed final in the preceding five days as of Dec 22.
- [ ] Restore remaining missing history where a source exists.
  No Unibet prices recovered for the 40-day outage.
- [x] [106](ev-model-experiments.md) verified a prior-season fit.
  The on-target Brier improvement disappeared on identical keys.
  All targets failed minimum selections and uncertainty bounds.
- [x] [105](ev-model-experiments.md) measured opposing styles.
  Shots on goal beat three mean Brier scores but failed paired
  and ROI bounds. Zero official closes among graded selections.
- [x] [104](ev-model-experiments.md) measured team-specific price
  errors across five targets. No adjusted paired improvement.
- [x] [103](ev-model-experiments.md) tested opposing goalkeeper
  saves on 243 graded fixtures. Lost to both price and control.
  Official closes on 17 of 256 early choices, none on graded picks.
- [x] [102](ev-model-experiments.md) verified that full-time shot
  criteria in the audited Kambi projections only offer overs.
  Exact linkage succeeded for 4,245/4,311 original price anchors.
- [x] [101](ev-model-experiments.md) verified fixed-choice margin
  sensitivity. None of the 140 second-half corner selections retained
  positive EV at the sample's December median overround.
- [x] [100](ev-model-experiments.md) historical movement transfer
  evaluated on five V2 markets. All five rejected.
- [x] [099](ev-model-experiments.md) verified historical forward/closing
  price extraction. 097 no-change path verified on hosted dry run.
- [x] [098](ev-model-experiments.md) verified the historical xG
  distribution comparison. All three targets rejected.
- [x] [097](ev-model-experiments.md) verified the frozen receipt-filtered
  pairs and the stored parent identities on V2.
- [ ] Verify automated 097 scoring, official CLV and evaluation on new
  in-domain matches. No performance evidence at freeze.
- [x] [096](ev-model-experiments.md) verified role reconstruction
  and reproduced the 078 and 079 training digests. All three role
  models rejected. Same-fetch raw verification remains partial.
- [x] Confirmed 079 total-shot support on two matches after settlement.
- [ ] Verify first new total-shot 079 prediction and exact receipt
  time agreement on future live results.
- [x] [095](ev-model-experiments.md) verified historical player
  production replay and 12/12 evening 079 early price comparisons.
  Both offline targets rejected. 079 remains unproven.
- [x] [094](ev-model-experiments.md) verified corner reconstruction
  from totals and three-way handicaps. Candidate rejected.
- [x] [093](ev-model-experiments.md) verified pre-match pressure
  estimation for each half of corners. Neither model qualified.
- [x] [092](ev-model-experiments.md) pressure model evaluation
  and offline grade-independent closing comparisons verified.
  All targets rejected, no change to production approval.
- [x] [091](ev-model-experiments.md) audited all 630 V2 historical
  results. Retained 567. Verified revised receipt handling locally.
- [ ] Confirm matching event hashes and receipts on a new hosted final.
- [x] [090](ev-model-experiments.md) verified pre-match game state
  estimates and virtual results. No target passed the screen.
- [x] [088](ev-model-experiments.md) verified conditional shot model
  with 73 inconsistent archive fixtures excluded. Both targets rejected.
- [x] [089](ev-model-experiments.md) verified a new historical subset
  of 5,828 matches from raw copies. Quarantined 265. Refit rejected.
- [x] [087](ev-model-experiments.md) next-price test verified on
  14,660 later observations. All three candidates rejected.
- [x] [086](ev-model-experiments.md) historical score-state features
  checked against verified totals and clocks. Both shot models rejected.
- [x] [085](ev-model-experiments.md) verified monotone probability
  curves on 33,942 full-time prices. No model beat its calibration control.
- [x] [084](ev-model-experiments.md) measured the incremental value
  of three-way dominance odds. Both candidates rejected.
- [x] [083](ev-model-experiments.md) verified player-price linkage and
  tested incremental value on team shot forecasts. Both rejected.
- [x] [082](ev-model-experiments.md) verified half-time corner data
  consistency and evaluated a conditional timing model. Rejected,
  no positive estimated prices across 3,502 observations.
- [x] Independent full-time price consistency tests for the three target
  statistics finished. [081](ev-model-experiments.md) rejected all three.
- [x] [080 multi-season strength test](ev-model-experiments.md) completed
  offline on 261 later matches. Lower Brier than V6, but rejected against
  price-only calibration. No production model or policy change.
- [x] All 18 fixtures have final scores, 17 priced matches have 123
  graded virtual selections and 112,818 graded formula observations.
  The 84 earlier selections have 84 verified official closes.
  Adelaide began before recovery and had no captured prices.
- [x] The hosted settlement refit 079 with 1,080 scores on 145 matches.
  Future data is still needed for a performance judgment.
- [x] Adaptive evaluation separates repeated positive prices from
  distinct markets and matches. Three prices on one market were verified.
  Public Modell at 390 and 1400 px showed one of five checks passed.
  See the [Swedish model checklist](modell-checklista.md).
- [x] Recovered the four older missing finals with 11,702 graded
  observations. Missing individual statistics and postponed matches
  remain unresolved.
- [x] First prospective 079 cycle through closing, correct final grade,
  automatic refit and paired Brier on one new match. No edge demonstrated.
- [x] Second prospective 079 batch on the same three shots-on-goal lines.
- [x] Confirmed hosted Dec 21 profiles and database-only fallback, all
  2,322 team contexts verified with no missing or extra matches.
- [x] Four price snapshots on 16541569, including three 079 batches
  with six prior official CLVs, three excluded self-comparisons.
- [x] Public match detail, Lag & odds, shows exact ML forecast histories
  with pending 079 and settled V6 including earlier official CLV. Verified
  6092d9c on mobile and desktop with two real fixtures.
- [x] First prospective 079 shots-on-goal predictions for 16541569.
  Three prices scored after fit and independently reproduced before kickoff.
- [x] The previous-day healthcheck ran on GitHub (50696960231),
  with zero calculation discrepancies and one explicit coverage gap.

2026-12-20 recovery supersedes older runtime snapshots below.

- [x] New hosted rolling import and regular pricing completed with persisted
  observations for all five registered ML models on nine fixtures.
- [x] Same live match rescored twice before kickoff with six earlier
  selections compared against the official T-10 line (16285128).
- [x] Local and production /auto odds history display the three stored model EV values
  for the same Fiorentina line on desktop and mobile.
- [x] Revised automatic chain observed for 16285128 from multiple prices
  through T-10, final statistics, settlement and the next shadow fit.
  At 17:03 UTC, 12 fixtures had three sets of 120 scores. The first
  finished fixture had 9 settled virtual selections and 7,068 graded
  formula rows. This verifies the lifecycle on one fixture.
- [x] A successful GitHub watch triggered the next hosted watch,
  regular scheduler and settlement without a Windows dispatch.
- [x] Native scheduled rolling import completed (50657018676).
- [x] All 17 Dec 20 matches still ahead at recovery received three
  price windows and scores from all five models. At 22:04 UTC verified
  14 settled fixtures and 84 strictly earlier official CLV comparisons.
- [x] Hosted automatic refit and paired comparison updated after 14
  outcomes. The model still matches market probabilities with zero
  positive-EV selections. No promotion evidence.
- [ ] Sustained timely scheduling of every core job without the local fallback.
- [ ] Historical result backlog reconciled. Postponements remain unresolved.
- [ ] Prospective comparison passes the [078 gate](ev-model-experiments.md).
- [x] First [079](ev-model-experiments.md) shot fit stored and verified
  for shots on goal, without generating predictions for earlier prices.
- [x] Actual total-shot prices have complete role history across five
  registered models on 16363726 and 16462550 at 15:10 UTC.
- [ ] Observe a newly captured total-shot price with pre-match history,
  subsequent grading and inclusion in a later 079 fit.
- [ ] Prospective 079 beats all three controls and passes the ROI and CLV gates.

Only fully evidenced behavior gets `[x]`. Implemented code, unit tests, or a
successful dry-run is not enough when the requirement needs a real live
lifecycle window.

Status details and evidence:

- [Work log](work-log.md)
- [Backend verification](v2-backend-verification-status.md)
- [Model experiments](ev-model-experiments.md)

Cron reliability remains `PARTIAL` on Dec 20. Hosted 50622683449 completed
11 captures with all 11 downstream runs successful. Concurrent replay on
16462562 produced no new rows or conflicts. The first automatic handoff
was successful. Delayed native schedules still need ongoing monitoring.

## Critical blockers

- [x] `VERIFIED` Capture a real T-10 odds window before kickoff. Production
  contains `976` official T-10 closing rows over `13` matches.
- [x] `VERIFIED` Capture real T-30 fallback rows and prove that a later T-10
  can upgrade the same near-close path without counting fallback as official
  CLV; hosted runs `32783401333` and `32786170511` proved `73` rows at each
  stage.
- [x] `VERIFIED` Materialize valid T-30 and official T-10 closing lines from
  live capture; production currently contains `5,203` closing rows.
- [x] `VERIFIED` Produce official CLV for an earlier forward selection.
  By 17:30 UTC on Dec 20, 62 earlier selections across 14 of today's
  fixtures had official T-10 comparisons. Historical coverage is still poor.
- [x] `VERIFIED` The product-facing CLV contract labels T-30 fallback
  separately from official evidence. The same run found 56 fallbacks,
  1,958 missing lines and 16 invalid closing times.
- [x] `VERIFIED` In-domain V6 forward predictions and settlements now exist;
  the current product sample contains `100` settled canonical rows, including
  `96` V6 rows and `4` legacy rows.
- [ ] `PARTIAL` Prove output parity for every original backend workflow.
- [ ] `PARTIAL` Remove the runtime dependency on the old repository's JS
  oracle so V2 can run independently.
- [ ] `PARTIAL` Production Vercel hosting and the server-side V2 read API are
  verified; monitoring, alerting, and full operational acceptance remain.
- [x] `VERIFIED` Settle the first active all-formula `js-v3`/frozen-ML shadow
  observations after their real matches finish and verify comparative ROI,
  calibration, and any available official CLV without altering captured rows.
  16285128 had 7,068 verified outcomes across 22 groups, with 1,347
  positive-EV virtual stakes and 890 official comparisons on those stakes.

## 1. Database and safety

- [x] V2 has a separate `ullebets_v2` database.
- [x] `app` and `ullebets_unibet` are treated as read-only references.
- [x] Every V2 write path hard-fails when `MONGODB_DB` is not `ullebets_v2`.
- [x] Raw source documents are stored separately from canonical/derived data.
- [x] Canonical collection names are suffix-free and legacy `*_v2` names have
  cleanup mappings.
- [x] Jobs record status and metrics through `job_runs`.
- [x] Audit, parity, and health report collection families exist.
- [x] Simulated timestamps are rejected in real write mode.
- [ ] `UNPROVEN` Run and save an explicit production index audit for every
  high-volume collection.
- [ ] `NOT STARTED` Define and verify backup, restore, retention, and disaster
  recovery procedures for `ullebets_v2`.

## 2. Support data, leagues, and teams

- [x] Support sources can be synchronized.
- [x] Canonical league records are persisted.
- [x] Canonical team records and aliases are persisted.
- [x] Opta/ranking support data is persisted with auditable source metadata.
- [x] The tested support sync completed with health and audit status `ok`.
- [ ] `PARTIAL` Prove team/league alias coverage across a complete active
  season for every target league.

## 3. Fixtures and match identity

- [x] Upcoming fixtures can be fetched from the live source. After replacing
  `RAPIDAPI_KEYS` with 15 configured keys, the 2026-08-23 write-mode run
  returned the complete 19-fixture schedule and the production read API
  returned the same 19 unique canonical fixtures.
- [x] Raw fixture payloads are stored before normalization.
- [x] Canonical fixtures and source links are created idempotently.
- [x] Empty fixture dates are accepted only after every configured league
  category returns an HTTP-successful source response.
- [x] Tested fixture windows produced stable per-date canonical records.
- [x] Tested Unibet events and SofaScore fixtures linked without guessing.
- [ ] `PARTIAL` Prove canonical match identity coverage across all supported
  leagues and a complete season.
- [ ] `PARTIAL` Reduce unresolved team/league mappings to an accepted
  production threshold and report that threshold continuously.

## 4. Statistics, results, and derived sports data

- [x] Raw match statistics can be fetched and stored.
- [x] Raw incidents can be fetched and stored.
- [x] Raw shotmaps can be fetched and stored.
- [x] Raw results can be fetched and stored.
- [x] Canonical match results can be rebuilt from raw data.
- [x] Corners, total shots, and shots on goal map to canonical
  stat/period/scope rows.
- [x] Tested finished matches produced 27 canonical primary-stat rows each.
- [x] The latest completed match date for every followed league is persisted:
  41/41 matches have raw statistics, incidents, shotmaps, results, scored
  canonical results, and exactly 27 primary-stat rows each.
- [x] Teamprofiles can be rebuilt from canonical history.
- [x] Historical Unibet main-line bias is materialized as 16,528 immutable
  observations and 2,112 leakage-safe rolling profiles. The immediate rerun
  inserted zero rows and replayed all 16,528 hashes without conflict.
- [ ] `UNPROVEN` Observe the first scheduled completed-match V2 forward bias
  refresh; the historical bootstrap does not prove live refresh operation.
- [x] A full V2 database teamprofile build completed after the 2026-08-12
  Cosmos repairs: 585 matches, 147,408 stats, 1,107 incidents, 1,105
  shotmaps, 265 profiles, and `ok` audit/health reports.
- [ ] `PARTIAL` The next hosted `update-teamstats-and-teamprofiles.yml` run
  must prove the same main-branch result through GitHub Actions.
- [ ] `PARTIAL` `matchups_score` rebuilt successfully on 2026-08-14 with
  1,278 deduplicated, 12-match recency-weighted rows across 8 mapped fixtures.
  Old-output parity and the unresolved Real Racing Club home-profile mapping
  still need acceptance evidence.
- [ ] `PARTIAL` `matchups_league_avg` rebuilt successfully on 2026-08-14 with
  the same 1,278 deduplicated, 12-match recency-weighted rows. Old-output
  parity and the unresolved Real Racing Club home-profile mapping remain open.
- [ ] `PARTIAL` Matchup outcome settlement is production-proven over 22-28
  August with `12,780` resolved score/league rows and automatic missing-date
  repair. The 2026-08-22 live dashboard is additionally verified at 40/40
  resolved cards after bounded source recovery. Terminal hosted scheduling on
  the final recovery commit and two source-empty fixtures still require
  acceptance evidence.

## 5. Unibet/Kambi odds

- [x] Unibet/Kambi events can be discovered for tested fixtures.
- [x] Full raw Kambi payloads are stored before normalization.
- [x] Event links connect source events to canonical matches.
- [x] Market offers are normalized without mutating raw payloads.
- [x] Odds rows carry source and snapshot metadata.
- [x] Odds at or after kickoff are excluded from model, ROI, and CLV.
- [x] Real T-3D capture has 678 valid prematch rows across 10 matches.
- [x] Real T-2D capture has 799 valid prematch rows across 10 matches.
- [x] Real T-1D capture has 817 valid prematch rows across 10 matches.
- [x] Real production T-2H capture has 242 valid prematch rows across three
  matches.
- [x] `VERIFIED` Real T-30M fallback capture exists in production.
- [x] `VERIFIED` Real T-10M capture exists in production.
- [x] `VERIFIED` Live closing lines are built from accepted final prematch
  snapshots, with T-30 fallback kept distinct from official T-10.
- [ ] `PARTIAL` CLV refresh produces `69` T-30 fallback comparisons for the
  current forward sample, but `0` official comparisons because no tracked bet
  overlaps the `976` official T-10 closing rows.

Current acceptance evidence:

- At `2026-08-27`, production has `5,203` closing rows, including `976`
  official T-10 rows over `13` matches.
- Hosted runs `32783401333` and `32786170511` prove one real T-30 -> T-10
  upgrade path with `73` rows at each stage.
- The current forward sample has `69` fallback comparisons and `0` official
  comparisons. Multiple other hosted runs entered T-30 but next ran after
  kickoff or outside the 5-14-minute T-10 window.
- Official selection CLV remains unchecked until the same immutable forward
  bet has a valid T-10 close; T-30 must remain preliminary evidence.

## 6. Model snapshots, analysis, and predictions

- [x] Model-ready snapshots can be produced from V2 database inputs.
- [x] Auto-analysis can produce candidates and a shortlist.
- [x] Daily, combo, and user-closing prediction exports can be persisted.
- [x] Forward predictions are immutable after creation.
- [x] V6 model artifact exists and its hash matches its manifest.
- [x] Registry V5 resolves to 20 immutable policies with a stable fingerprint.
- [x] Production forward scoring is configured to use only the frozen V6
  artifact and a separate immutable V6 forward-policy registry.
- [x] A separate all-formula shadow registry freezes 16 JS entrypoints and the
  five existing ML artifacts. It writes immutable first-capture observations
  for evaluation only and cannot create registered real selections outside the
  V6 forward policy.
- [x] Active JS formula evidence uses the odds-snapshot time, canonical numeric
  precision, schema `js-v3`, and a platform-independent source fingerprint.
  Replays validate and reuse first-capture evidence instead of recalculating
  mutable support/team inputs into the same observation identity.
- [x] Immutable score persistence preserves stored rows and accepts only
  machine-precision-equivalent raw feature values (absolute tolerance
  `1e-12`) while independently validating derived feature fingerprints;
  material changes and corrupt fingerprints still fail closed.
- [x] A production-database V6 rerun reused 105 frozen rows with zero
  conflicts, including 49 precision-equivalent rows, and created no forward
  bets.
- [ ] `PARTIAL` The next hosted V6 rerun must confirm that an equivalent
  existing production score is reused without an immutable-conflict failure.
- [x] V6 scoring ran at regular and closing checkpoints on hosted jobs.
  See Dec 20 lifecycle reconciliation above.
- [x] Training-domain filtering excludes unknown leagues from evidence.
- [x] Historical experiments 000-077 are documented with negative results.
- [x] The strongest historical V6 policy has leakage-safe walk-forward evidence.
- [x] Scored upcoming matches from a V6-supported league before kickoff.
- [x] Settled untouched in-domain V6 selections, including 16285128.
- [ ] `BLOCKED` Reach the promotion gate: at least 300 settled bets, 150 match
  clusters, 80% CLV coverage, positive mean CLV, positive clustered lower
  bound, corrected p-value below 0.05, and clean audits.

## 7. Settlement, ROI, and CLV

- [x] Over wins only when actual is greater than line.
- [x] Under wins only when actual is lower than line.
- [x] Equal actual and line settles as push with zero PnL.
- [x] Decimal-odds PnL uses win `odds - 1`, loss `-1`, and push `0`.
- [x] Duplicate snapshot exposure is deduplicated per market selection.
- [x] Invalid timing rows remain auditable but cannot receive PnL or CLV.
- [x] Operational forward rows have been settled against canonical outcomes.
- [x] Forward-results output separates open, settled, and excluded rows.
- [x] Started forward exposures with unresolved actuals are recovered by exact
  immutable match identity before the hourly settlement chain. The 2026-08-23
  production repair enriched 7 missed fixtures and settled all 11 affected
  22 August V6 journal exposures (5 wins, 6 losses, 0 missing actuals).
- [x] Formula shadow results share canonical settlement and official-closing
  contracts. Positive EV carries a virtual 1u stake, non-positive scores remain
  0u calibration evidence, and pending or excluded rows cannot enter ROI, PnL,
  win/loss, calibration, or CLV denominators.
- [x] Hosted result refresh `32796715652` created 9,358 formula-result rows with
  9,358 pending, 0 settled, 0 excluded, and 0 official CLV observations. This
  verifies result lifecycle creation, not post-match settlement.
- [ ] `UNPROVEN` Run the formula-result chain after the four current fixtures
  finish and verify exact actual, win/loss/push, stake, PnL, and idempotent
  replay on settled production rows.
- [ ] `UNPROVEN` Produce model-specific in-domain forward ROI.
- [ ] `UNPROVEN` Produce model-specific in-domain CLV and beat-close rate.

## 8. Audits and data quality

- [x] Odds timing leakage audit exists and has excluded real violations.
- [x] Outcome mapping and push-rule audits exist.
- [x] Duplicate exposure audit exists.
- [x] Feature leakage checks enforce historical availability before kickoff.
- [x] Database safety audit exists.
- [x] Job health and stale-run reporting exist.
- [x] Fixture ingestion now fails closed on a failed or unreachable source;
  a valid HTTP-successful empty payload remains distinct from an outage.
- [ ] `PARTIAL` Source connectivity audit still reports failed endpoints and
  requires endpoint-by-endpoint triage.
- [ ] `PARTIAL` Complete raw coverage and match-mapping acceptance across a
  full active-season window.
- [ ] `PARTIAL` Complete closing/CLV coverage audits after valid live closings
  exist.

## 9. Automation and operations

- [x] Original workflow names have V2 job mappings.
- [x] Shared GitHub Actions runner enforces `ullebets_v2`.
- [x] Emergency dry-run mode exists.
- [x] The hourly Actions scheduler owns only regular production checkpoints.
  Closing no longer depends on workflow enable/disable calls or `actions:write`;
  a separate 15-minute seed schedule starts bounded runner-owned sessions.
- [x] Hosted scheduler run `30949327663` on 4 August saw all 10 current future
  fixtures, correctly selected zero due checkpoints, and completed with zero
  errors plus persisted audit/health status `ok`.
- [x] T-2H is assigned to the hourly job; T-30/T-10 are exclusively assigned
  to the closing watcher. T-30 is accepted for product CLV but remains
  ineligible for official model-promotion CLV; T-10 is preferred and eligible.
- [ ] `PARTIAL` The new watcher removes minute-precision dependence after a
  runner starts: it watches up to four hours, polls every minute, owns a
  three-minute renewable Mongo lease, persists heartbeat/session state,
  retries transient failures, and allows expired-lease takeover. Local
  closing/read/automation tests pass `77/77`, but the branch has not yet run
  from hosted `main` and the current `230` tracked bets still have `0`
  promotion-eligible T-10 CLV rows.
- [x] EV shadow runtime versions are pinned to the frozen manifests; hosted
  production write-mode run `30672830616` passed all four scorers. It produced
  zero rows because no upcoming canonical model markets existed.
- [x] Every accepted checkpoint/closing capture now invokes the registered
  all-formula materializer for the exact persisted match keys, and the
  settlement workflow refreshes formula results after canonical settlement
  and CLV. Hosted replay `32796556700` reused all 9,358 observations with 0
  inserts, 9,358 existing, 0 conflicts, and 0 oracle errors.
- [ ] `PARTIAL` Prove every scheduled workflow in real write mode through a
  complete prematch-to-postmatch lifecycle.
- [ ] `PARTIAL` Post-match recovery has distinct concurrency, exact unresolved
  forward targeting, a minimum-age guard, and recovery-before-settlement
  ordering. Production data and the full local suite are verified; a hosted
  run from the merged `main` SHA remains required.
- [x] Hosted T-30/T-10 capture started V6 in the same workflow,
  verified against Dec 20 stored pre-kickoff scores.
- [ ] `PARTIAL` Attach persisted parity/health evidence to every workflow run.
- [ ] `NOT STARTED` Add production alerting for stale jobs, failed sources,
  missing odds, mapping failures, and missed closing windows.
- [ ] `NOT STARTED` Define operational ownership and recovery procedures for
  failed scheduled jobs.

## 10. V2 independence and original-backend parity

- [x] The old databases are not V2 write targets.
- [x] The parity matrix maps every known original workflow to a V2 job.
- [x] V2 has replacement scripts for fixtures, enrichment, support, odds,
  snapshots, settlement, analysis, exports, and training exports.
- [ ] `PARTIAL` Replace the remaining legacy JS oracle runtime dependency with
  native V2 behavior.
- [ ] `PARTIAL` Mark every workflow parity row accepted with saved count and
  quality comparisons.
- [ ] `PARTIAL` Verify `matchups_score`, `matchups_league_avg`, and matchup
  settlement output parity.
- [ ] `PARTIAL` Verify training-export sample and stat/scope/period parity.
- [ ] `PARTIAL` Demonstrate that V2 can run end-to-end with the old repository
  unavailable.

## 11. Frontend and product surface

- [x] `VERIFIED` A stable read-only API now exposes the fixture/dashboard, match, league, team, Auto, results, model, and system contracts required by the frontend without adding write behavior.
- [x] `VERIFIED` The complete `style-1` frontend is implemented across four primary destinations plus match, team, league, model, system-status, and real not-found routes.
- [x] `VERIFIED` Today's/upcoming matches and match detail are rendered from read contracts, including available scores, market offers, actuals, checkpoints, team comparison, and forward evidence. The selected dashboard date filters on the derived Stockholm-local kickoff date rather than fixture `source_date`; the protected Vercel production API verified the `2026-08-22` contract at 19 matches, including Hull City and excluding Arsenal, and the repaired `2026-08-23` source/import/read path at the supplied 19 matches (6 Brasileirão Série A, 4 Serie A, and 3 each in Premier League, La Liga, and Ligue 1). Production deployment `dpl_DcbJPcrn5eHBH642oPpmekLStz6J` additionally proves real league, team, and match drilldowns through Vercel's one- and two-segment function routes and a browser click-through.
- [x] `VERIFIED` Team statistics are explorable by home/away context, FOR/AGAINST orientation, period, rank, and league-relative deviation; league stat rankings are also available.
- [x] `VERIFIED` Matchup cards expose available market-bias profiles as a
  compact UNDER/OVER rail with signed residual, over/non-push sample,
  confidence segments, explicit thin-data state, and accessible Swedish text.
- [x] `VERIFIED` Registered forward selections expose offered odds, model probability, expected ROI field, model/policy identities, and persisted runtime status without presenting observation counts as proof.
- [x] `VERIFIED` Settled forward-result rows can show persisted ROI/PnL, closing odds, official CLV status/value, settlement state, exclusions, and linked match/team/league entities. This verifies the product surface, not positive forward efficacy.
- [x] `VERIFIED` The unified Auto read contract exposes all `69` accepted T-30
  comparisons, exact CLV distance, beat/miss/match-close state, closing quality,
  checkpoint, and exact-market odds history for both open and settled selections;
  open rows read immutable market snapshots before a result exists, while
  missing closing remains explicit.
- [x] `VERIFIED` Auto and Resultatloop are consolidated into one primary
  `Spel & resultat` route with open, corrected, won, lost, push, and excluded
  filters. Legacy `/resultatloop` links redirect to the settled filter without
  issuing the old results request.
- [x] `VERIFIED` The V2 checkpoint-journal contract keeps each snapshot
  as a separate 1u evaluation, groups only presentation rows, exposes
  stat/scope/period/direction/checkpoint filters, and labels unsupported match
  offers as model-missing. Feature commit `1243355` is on `origin/main`, and
  Vercel production deployment `dpl_7yabEkwkhqdA2dkcQkeEph1DFUFa` is `Ready`.
  Hosted write-mode lifecycle evidence remains unchecked above.
- [x] `VERIFIED` `/api/v1/formula-performance` and `/modell` expose the separate
  all-formula shadow comparison with formula, family, statkey, scope, period,
  direction, league, checkpoint, status, and +EV/all-score filters. The UI
  explains 1u, evidence volume, ROI, official CLV, beat-close rate, and Brier;
  sorts by evidence rather than inspected ROI; and shows unavailable metrics
  as `—`. Live desktop and 390px browser checks plus a successful first-request
  read on deployment `dpl_7XCf1Hmv5sFcGQvdwRq6Rj8YPWmk` reproduced a
  four-filter slice of 109 +EV
  observations over 3 matches and 480 total scores.
- [ ] `PARTIAL` Data freshness, missing-data, exclusion, health, and audit states are shown on the relevant surfaces, but uniform freshness metadata across every product section still depends on the source/read contract carrying it.
- [x] `VERIFIED` Responsive and accessibility contracts are covered by the hosted frontend gate: primary/mobile navigation, keyboard skip-link, visible focus behavior, reduced-motion handling, narrow-layout containment, route-shell smoke tests, strict TypeScript, lint, and production build all pass on `style-1` run `31648971262`; the current unified-results checkout additionally passes 61 frontend tests, lint, production build, and live desktop/390px browser checks including hover, focus, Escape, and touch/click odds movement.

## 12. Release readiness

- [x] README, `.env.example`, healthcheck, smoke test, work log, and agent
  instructions exist.
- [x] Current V2 regression suite passes `555/555` on the all-formula checkout;
  the frontend passes 59 tests across 18 files, lint, and production build. The
  earlier hosted `434/434`
  backend-isolation run `31648971290` remains preserved as historical
  evidence.
- [x] The V2 worktree was committed and merge-verified without secrets,
  caches, or unnecessary generated data; the clean merged checkout passed
  `392/392` tests at that checkpoint.
- [x] `VERIFIED` Vercel hosts the Style-1 SPA and read-only Python API at
  `ullebets-prod-preview.vercel.app`. Sensitive Production-only
  `MONGODB_URI` and `MONGODB_DB=ullebets_v2` are configured server-side;
  production health and dashboard reads return `200`, while write requests are
  rejected with `405`. Existing Vercel SSO protection remains enabled for
  `vercel.app` URLs until a separate access-policy decision is made.
- [ ] `NOT STARTED` Run a production acceptance test over at least one complete
  in-domain match lifecycle.
- [ ] `NOT STARTED` Define release rollback, database recovery, and incident
  response.

## Definition of done

The app is complete only when every checkbox above is checked. A historically
positive model is not enough: the product must fetch, snapshot, predict,
settle, audit, display, and operate automatically on real in-domain matches
without reading the old repository or writing to the old databases.

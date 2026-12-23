# Broad pre-kickoff CLV protocol, 2026-12-23

Protocol before fitting. The historical questions are distinct from the original
official T-10 pilot. Use the first available pre-match batch per fixture with
at least two distinct offers and at least 60 minutes left. Select two different
offers, never condition eligibility on a future line. Grade the same fixture,
event, kickoff, market, period, team scope, line and direction at official T-10
if available, otherwise at the last strictly later valid quote before kickoff.
Report missing, delay to kickoff, official and proxy strata separately. No self
comparisons or substitution. Reject conflicting prices and known bad keys.
Use all reliable inputs. Separate the broad price panel from the in-domain
model panel and keep source eras visible.

Chronological evaluation by fixture. Earliest 60% development, next 20%
validation, final 20% locked historical comparison, splitting on UTC kickoff
days. Purge training matches not finished before earliest next decision.
Train directly on percentage price change, compare regularized regression,
boosted trees and simple fixed rules. Pick the best validation mean among
rules with at least 70% coverage and 30 graded choices, break ties by name.
If none qualify, diagnostic only. Report equal volume, coverage, common-match
results and paired match uncertainty. No refit on test, no optimizing the
cutoffs after inspecting outcomes. Cluster by match. Minimum 95% coverage
and 100 joint complete new fixtures for a superiority claim, with lower
simultaneous confidence bounds above zero vs every comparator. Previously
examined historical fixtures never count as independent prospective data.
The pre-existing 300-match prospective protocol remains unchanged.

## Historical result, 2026-12-23

**PARTIAL. No rule passed the broad validation coverage gate.** Treat
the tree and ridge fits as research candidates. Their mean difference
on jointly complete test matches was less than 0.001 percentage points.
Unlike the earlier T-30 pilot, this study starts with the first qualifying
price batch, which can be several days before kickoff. The two studies
answer different questions.

### Evidence and limitations

Local input through Dec 22 UTC. 45,010 valid Kambi snapshots at T-2h,
T-30 and T-10 on 488 fixtures, 2,608 official lines, corrected 081/082
inputs including 347 in-domain fixtures, original historical team counts
and both immutable market exclusion lists. 45 fixtures lacked event IDs
in this snapshot extract. The read API supplied fixture details for 45/45.
39 supplied a single Kambi event and matching checks for enough published
V6 prices. The remaining six contributed no eligible observations.
For the earlier receipts the event association is inferred from a unique
fixture/event/kickoff link, not independently reverified from raw payloads.
A later price means latest in these extracts. The complete all-checkpoint
V2 export and V1 source receipts were unavailable in this run. The prior
099 report with 936 historical fixtures is not row-level input.

84,511 clean direction quotes on 527 fixtures. At the first simultaneous
batch with at least two offers, 33,759 sides, 12,228 observed changes
on 320 fixtures, including 3,596 official pairs on 33 and 8,632 proxies
on 288 (one fixture has both). 207 fixtures have no usable later quote.
No self-grading of a sole quote. Matching rejects conflicting prices,
non-half lines, invalid markets and post-kickoff receipts. Markets include
corners, shots, shots on target, cards and offsides when available.

Regression target = 100 ? (entry odds / reference odds ? 1). Models use
match-balanced training weights, implied prices, overround, odds ladder,
line, market identity, direction, time to kickoff, league and rolling
team counts available before the price. History features are zero plus
sample size zero when unavailable. V6 probabilities only in the separate
in-domain panel with predictions available within five minutes and at
least an hour before kickoff. No grades, profit or later prices as inputs.
The preliminary local sensitivity run lacked the 39 extra fixtures.
League identity for early receipts was subsequently filled from the same
fixture, rather than a missing marker. No model or threshold was tuned.

### Results on the final chronological block

287 train fixtures, 99 validation, 17 embargoed, 124 test. The test spans
Oct 24 to Dec 21. Some fixtures had already been studied elsewhere. Only
43 validation fixtures supplied any later price. The trees scored +3.261%
on 85/198 validation choices, ridge +2.933% on 86/198. Neither reached 70%.
Each test rule made 248 choices, two per match. 66 test fixtures supplied
at least one measurable movement. The joint column uses 56 fixtures across
11 days, two observed choices per rule on each fixture.

| Rule | Measured / 248 | All measured | Official only | Last only | Joint |
|---|---:|---:|---:|---:|---:|
| Boosted trees | 129 | +1.623% | +2.449% (37) | +1.292% (92) | +1.590% |
| Ridge | 127 | +1.546% | +2.420% (36) | +1.200% (91) | +1.590% |
| Fixed random order | 132 | +0.821% | +1.131% | +0.686% | +0.685% |
| Away half corners first | 130 | +0.480% | +0.199% | +0.601% | +0.547% |
| Closest to 2.00 | 129 | +0.419% | +0.910% | +0.199% | +0.176% |
| Highest | 127 | +0.397% | +0.832% | +0.225% | +0.341% |
| Key order | 131 | +0.044% | +0.229% | ?0.034% | +0.136% |
| Favorite | 124 | ?0.060% | ?0.386% | +0.063% | ?0.077% |

The trees beat the reference price 69 times, tied 10, lost 50. Deleting
any one match retained at least +1.271%. However, the median proxy was
247 minutes before kickoff and 14 were more than a day early. Missing
119 choices averaging ?1.760% would erase the entire measured gain.
Day-cluster bootstrap on all 56 joint matches (10,000 draws, seed 2312)
gave trees minus ridge ?0.0003 pp [?0.6893,+0.6243], trees minus highest
+1.249 pp [?1.0685,+2.6186]. No independent superiority claim.

V6 panel: 87 qualifying matches, 50/19/18 train/validation/test. Validation
selected V6. In test V6 achieved +0.678% on 32/36, ridge +2.892% on 32,
trees +2.157% on 31, highest price +2.731% on 31. Only 15 fully shared
fixtures. All measured quotes here were official. This smaller experiment
does not determine the main ranking.

### Next test

Retain trees as the primary research candidate and ridge as the challenger.
Use all checkpoints and V1 receipts with verified identities before a new
historical replay. Then lock both on the next 300 new fixtures, two offers
each, against all listed controls. Preserve the 30-day, 570/600 official
coverage and 270 joint fixture gates in the original protocol. Report proxy
results separately, including age bands. Do not select using closing
availability. No production model changes or wagers.

### Replay

Python 3.13, pandas 2.2.3, scikit-learn 1.7.1, NumPy 2.2.2, DuckDB 2.0.1.
Use the private local cache in data/v2/clv. The first two commands are
only for preparing an empty cache with authorized read-only MONGODB_URI
and the public API. Omit --three-checkpoints for the full V2 follow-up.
That changes the inputs. Do not mix the two runs. Normalized local quote
digest fe38395fc72b28cec1056f4293606bcc2b7afb268fa8ef889f76e744251782b3.
Historical files are mutable upstream. Compare the digest before attributing
any exact replay. Local output includes both model fits, decisions and
score summaries. Use a new output directory.

~~~sh
python scripts/offline_v2/capture_broad_clv.py --three-checkpoints
python scripts/offline_v2/clv_api_gaps.py
python scripts/offline_v2/clv_broad.py --out data/v2/clv/new-run
python scripts/offline_v2/audit_broad_clv.py data/v2/clv/new-run
python scripts/offline_v2/clv_stability.py data/v2/clv/new-run
python -m unittest discover -s scripts/offline_v2 -p 'test_clv*.py'
~~~

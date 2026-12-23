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

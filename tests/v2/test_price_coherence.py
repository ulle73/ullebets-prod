import numpy as np
import pandas as pd
import pytest
from scipy.stats import poisson

from ullebets_v2.ev_model.price_coherence import DAY, fit, replay, select, settle, triples


def prices(match="a", day=5, stat="totalShots"):
    records = []
    for scope, rate, line in [("home", 4, 3.5), ("away", 3, 2.5), ("all", 8, 7.5)]:
        prob = poisson.sf(line, rate)
        corner = stat == "cornerKicks"
        records.append(dict(match_key=match, start=day * DAY + 3600, observed=day * DAY + 100,
                            created=day * DAY + 110, line=line, odds=1 / prob,
                            under=1 / (1 - prob) if corner else np.nan, stat=stat, scope=scope,
                            home="1", away="2", v6=.55, key=match + scope, offer=match + scope))
    return pd.DataFrame(records)


def test_same_instant_only_and_expected_gap_signs():
    rows = prices().astype({"observed": float})
    rates = triples(rows).set_index("scope")
    assert rates.loc["home", "gap"] == pytest.approx(.5)
    assert rates.loc["away", "gap"] == pytest.approx(1 / np.sqrt(3))
    assert rates.loc["all", "gap"] == pytest.approx(-1 / np.sqrt(8))
    rows.loc[0, "observed"] += .001
    assert triples(rows).empty
    with pytest.raises(ValueError, match="conflicting"):
        triples(pd.concat([rows, rows.iloc[:1]]))


def test_balancing_removes_margin_and_ignores_outcomes():
    rows = prices(stat="cornerKicks")
    rows[["odds", "under"]] /= 1.06
    alt = rows.iloc[:1].assign(line=4.5, odds=1.88, under=1.88, actual=100)
    picked = triples(pd.concat([rows, alt], ignore_index=True))
    assert len(picked) == 3
    assert picked[picked.scope == "home"].price.item() == pytest.approx(.5)
    assert picked[picked.scope == "home"].line.item() == 4.5
    with pytest.raises(ValueError, match="under"):
        triples(rows.assign(under=np.nan))


def test_first_decision_even_if_later_price_is_higher_and_no_self_clv():
    rows = prices(stat="cornerKicks").assign(candidate=[.45, .55, .55], y=0, available=6 * DAY)
    later = rows.assign(candidate=.99, decision=5 * DAY + 150)
    selected = select(pd.concat([later, rows.assign(decision=5 * DAY + 110)], ignore_index=True))
    assert selected.side.item() == "under"
    assert selected.scope.item() == "home"
    close = selected[["offer", "match_key", "stat", "line", "scope", "start"]].copy()
    close = close.assign(close_time=selected.decision, close_under=2., close_over=1.75)
    result = settle(selected, close, 7 * DAY)
    assert result.clv.isna().all()
    assert result.profit.item() == pytest.approx(selected.taken.item() - 1)
    close["close_time"] += 1
    assert settle(selected, close, 7 * DAY).clv.item() == pytest.approx(selected.taken.item() / 2 - 1)
    assert settle(selected, close, 6 * DAY).empty


def test_price_comparison_does_not_depend_on_grade_or_accept_future_receipts():
    from ullebets_v2.ev_model.price_coherence import compare_closes

    p = prices(stat="cornerKicks").iloc[:1].assign(side="over", taken=2.)
    p["decision"] = p.start - 1500
    close = p[["offer", "match_key", "stat", "line", "scope", "start"]].assign(
        close_time=p.start - 600, close_over=1.6, close_under=2.2)
    cutoff = p.start.item()
    assert compare_closes(p, close, cutoff).clv.item() == pytest.approx(.25)
    assert compare_closes(p, close, cutoff - 600).clv.isna().all()
    assert compare_closes(p, close.assign(line=99.5), cutoff).clv.isna().all()
    assert compare_closes(p, close.assign(close_time=cutoff), cutoff + 1).clv.isna().all()


def test_replay_never_trains_on_the_current_match_or_late_results():
    archive = triples(prices("old", 1)).assign(y=[0, 0, 1], available=2 * DAY)
    quotes = pd.concat([prices("a", 5), prices("b", 6), prices("c", 7)], ignore_index=True)
    counts = quotes[quotes.scope == "home"][["match_key", "stat", "home", "away", "start"]].copy()
    counts = counts.assign(available=[6 * DAY, 8 * DAY, 8 * DAY], h=2, a=1)
    result = replay(archive, quotes, counts)
    changed = replay(archive, quotes, counts.assign(h=30))
    np.testing.assert_allclose(result.candidate[:6], changed.candidate[:6])
    assert not np.allclose(result.candidate[6:], changed.candidate[6:])
    assert (result.train_end < result.day).all()
    assert (result.gap_weight >= 0).all()
    with pytest.raises(ValueError, match="training"):
        fit(archive, 2 * DAY, with_gap=True)

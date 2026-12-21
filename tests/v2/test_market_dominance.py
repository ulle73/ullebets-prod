import numpy as np
import pandas as pd
import pytest
from scipy.special import logit
from scipy.stats import poisson

from ullebets_v2.ev_model.market_dominance import TARGETS, discrepancy, dominance

ROLES = {123: "home", 456: "away"}


def offer():
    outcomes = [dict(type=kind, odds=odds, participantId=pid, status="OPEN", line=None)
                for kind, odds, pid in [("OT_ONE", 2000, 123), ("OT_CROSS", 5000, None),
                                        ("OT_TWO", 2500, 456)]]
    return dict(criterion=TARGETS["cornerKicks"], tags=["OFFERED_PREMATCH"], kind=2,
                lifetime="FULL_TIME", outcomes=outcomes)


def test_removes_vig_and_splits_draw():
    row = offer()
    assert dominance([row], ROLES, "cornerKicks") == pytest.approx(.6 / 1.1)
    assert dominance([row], ROLES, "shotsOnGoal") is None
    assert dominance([row, row], ROLES, "cornerKicks") is None
    assert dominance([row], {123: "away", 456: "home"}, "cornerKicks") is None
    row["outcomes"][1]["status"] = "SUSPENDED"
    assert dominance([row], ROLES, "cornerKicks") is None
    row["outcomes"].pop()
    assert dominance([row], ROLES, "cornerKicks") is None


def prices(h, a, probability):
    rows = []
    for index, (scope, rate) in enumerate([("home", h), ("away", a), ("all", 11.)]):
        line = rate - .5
        over = poisson.sf(line, rate)
        rows.append(dict(match_key="a", scope=scope, stat="cornerKicks", line=line,
                         observed=2., start=500., created=3.+index, price=over,
                         odds=1/over, under=1/(1-over), dominance=probability))
    return pd.DataFrame(rows)


def test_equal_team_rates_give_neutral_reference_and_opposite_signs():
    frame = discrepancy(prices(5., 5., .6)).set_index("scope")
    assert set(frame.index) == {"home", "away"}
    assert frame.loc["home", "difference"] == pytest.approx(logit(.6))
    assert frame.loc["away", "difference"] == pytest.approx(-logit(.6))
    assert (frame.decision == 5.).all()


def test_reference_agrees_with_direct_poisson_sum_and_team_exchange():
    a = discrepancy(prices(6., 4., .65)).set_index("scope")
    b = discrepancy(prices(4., 6., .35)).set_index("scope")
    goals = np.arange(60)
    direct = poisson.pmf(goals, 6.6) @ (poisson.cdf(goals - 1, 4.4) + .5 * poisson.pmf(goals, 4.4))
    assert a.loc["home", "reference"] == pytest.approx(direct)
    assert a.loc["home", "difference"] == pytest.approx(b.loc["away", "difference"])


def test_no_asynchronous_price_mixing():
    rows = prices(6., 4., .65)
    rows.loc[0, "observed"] += .001
    with pytest.raises(ValueError, match="simultaneous"):
        discrepancy(rows)

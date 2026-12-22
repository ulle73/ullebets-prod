import pandas as pd
import pytest
from scipy.stats import poisson

from tests.v2.test_shot_offers import shot_offer
from ullebets_v2.ev_model.keeper_signal import companion, extract, replay


def sample():
    raw = shot_offer()
    template = raw["offers"][0]
    over = dict(template["outcomes"][0], odds=2000, line=1500)
    goal = dict(template, criterion=1001159967, label="Total Goals by AC Milan",
                outcomes=[over, dict(over, type="OT_UNDER", odds=1800)])
    save = dict(template, criterion=2100086017, label="Goalkeeper Saves - Roma",
                outcomes=[dict(over, line=3500)])
    raw["offers"].extend([goal, save])
    return raw


def test_home_shots_require_opposite_keeper_and_proportional_goals():
    raw = sample()
    t = raw["fetched_at"]
    p = dict(stat="shotsOnGoal", scope="home", match_key="k", observed=t,
             created=t + 1, line=4.5, price=1 / 2.05, under=None)
    frame, count = extract([p, dict(p, stat="totalShots")], {("k", t): raw})
    assert count == {"matched": 1}
    r = frame.iloc[0]
    assert r.keeper_side == "away"
    assert poisson.sf(1, r.goal_rate) == pytest.approx(18 / 38)
    assert poisson.sf(3, r.save_rate) == pytest.approx(.5)
    assert poisson.sf(4, r.direct) == pytest.approx(p["price"])
    raw["offers"][-1]["label"] = "Goalkeeper Saves - AC Milan"
    assert extract([p], {("k", t): raw})[1] == {"no_save": 1}
    with pytest.raises(ValueError, match="as-of"):
        replay(frame.assign(key="p", start=t + 100, latest_input=t + .1))


def test_reject_broken_ladder_and_wrong_goal_pair():
    raw = sample()
    _, goal, save = raw["offers"]
    other = dict(save["outcomes"][0], line=2500, odds=1700)
    raw["offers"].append(dict(save, outcomes=[other]))
    assert companion(raw, "away", saves=True) == (3.5, .5)
    other["odds"] = 2300
    assert companion(raw, "away", saves=True) is None
    other["line"] = 3500
    assert companion(raw, "away", saves=True) is None
    goal["outcomes"][1]["line"] = 2500
    assert companion(raw, "home", saves=False) is None


def test_match_saves_need_match_criterion_and_label():
    raw = sample()
    save = raw["offers"][-1]
    save.update(criterion=2100086019)
    assert companion(raw, "all", saves=True) is None
    save.update(label="Goalkeeper Saves (Settled using Opta data)")
    assert companion(raw, "all", saves=True) == (3.5, .5)
    save["outcomes"][0]["status"] = "SUSPENDED"
    assert companion(raw, "all", saves=True) is None

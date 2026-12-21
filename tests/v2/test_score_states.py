import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.score_states import profiles, project, timeline, verified_history


def shot(minute, seconds, home, goal=False, extra=0):
    return dict(time=minute, timeSeconds=seconds, isHome=home, addedTime=extra,
                shotType="goal" if goal else "miss", goalType="regular" if goal else None)


def event():
    return dict(match_key="a", home="1", away="2", start=0, available=20000, score=[1, 1],
                shots=[shot(46, 2720, False), shot(45, 2710, False, True, 1),
                       shot(11, 630, True), shot(6, 300, True, True)],
                events=[dict(incidentType="period", text=t, homeScore=1, awayScore=1)
                        for t in ("HT", "FT")] + [
                    dict(incidentType="goal", incidentClass="regular", time=6,
                         isHome=True, homeScore=1, awayScore=0),
                    dict(incidentType="goal", incidentClass="regular", time=45,
                         isHome=False, homeScore=1, awayScore=1)])


def test_scoring_shot_belongs_to_state_before_goal_and_added_time_is_not_exposure():
    # 300 seconds level before the goal, the second half starts level again.
    # The second-half shot at 46:00 must not precede first-half stoppage time.
    row = event()
    row["shots"][1]["timeSeconds"] = 2730
    assert timeline(row, (2, 2)) == (0, 3000, 2400, 0, 1, 1, 0, 1, 0)


def test_reject_ambiguous_goal_and_disputed_counts():
    row = event()
    with pytest.raises(ValueError, match="shot_count"):
        timeline(row, (3, 2))
    row["shots"].append(shot(6, 300, False))
    with pytest.raises(ValueError, match="ambiguous_goal"):
        timeline(row, (2, 3))
    row = event()
    row["events"][2]["awayScore"] = 1
    with pytest.raises(ValueError, match="progression"):
        timeline(row, (2, 2))
    row = event()
    row["events"].append(dict(incidentType="card", incidentClass="yellowRed"))
    with pytest.raises(ValueError, match="dismissal"):
        timeline(row, (2, 2))


def test_latest_required_input_and_reversed_opponent_state():
    rows = [dict(event(), match_key=str(i)) for i in range(6)]
    counts = pd.DataFrame([dict(match_key=str(i), start=0, home="1", away="2",
                                h=2, a=2, available=30000) for i in range(6)])
    history, audit = verified_history([*rows, rows[0]], counts)
    assert audit == {"duplicate": 1}
    with pytest.raises(ValueError, match="earlier"):
        profiles(history, 30000)
    rates = profiles(history, 30001)
    assert rates.loc["1", "for_ahead"] == pytest.approx(rates.loc["2", "against_behind"])
    batch = pd.DataFrame([dict(home="1", away="2", scope=s) for s in ("home", "away", "all")])
    result = project(batch, history, 30001)
    assert (result.latest_event == 30000).all()
    for feature in ["shot_rate", "tied_change", "pressure_change"]:
        assert result[feature].iloc[2] == pytest.approx(result[feature].iloc[:2].sum())


def test_unobserved_state_stays_finite():
    row = event()
    row["shots"] = [shot(1, 5, True), shot(89, 5300, False)]
    row["score"] = [0, 0]
    row["events"] = [dict(e, homeScore=0, awayScore=0) for e in row["events"][:2]]
    counts = pd.DataFrame([dict(match_key="a", start=0, home="1", away="2", h=1, a=1, available=20000)])
    history, _ = verified_history([row], counts)
    assert np.isfinite(profiles(history, 30000)).all().all()

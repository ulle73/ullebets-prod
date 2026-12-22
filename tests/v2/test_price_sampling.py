import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.price_sampling import attribution, classify, opening_summary


def test_sampling_includes_warmup_and_ambiguous_openings():
    raw = pd.DataFrame(dict(key=list("abcdef"), stat="shotsOnGoal", match_key="a",
                            scope=["all", "all", "away", "away", "home", "all"],
                            observed=[5, 6, 8, 8, 9, 10], start=1000))
    scored = raw.iloc[1:].assign(decision=[7, 8, 8, 9, 100])
    assert classify(scored, raw)["sample"].tolist() == ["repeat", "ambiguous", "ambiguous", "opening", "late"]
    with pytest.raises(ValueError):
        classify(scored, raw.iloc[2:])


def test_openings_are_match_weighted_and_unknown_choices_keep_their_closes():
    frame = pd.DataFrame(dict(key=list("abcd"), stat="cornerKicks", match_key=["a", "a", "b", "c"],
                              sample="opening", lead_minutes=[50, 50, 30, 20], price=.5, y=[1, 1, 0, np.nan],
                              side="under", taken=2., clv=[np.nan, np.nan, np.nan, .1]))
    report = opening_summary(frame)
    assert report["over_rate"] == .5 and report["median_lead_minutes"] == 40
    with pytest.raises(ValueError):
        attribution(frame)
    parts = attribution(frame.iloc[1:])["opening"]
    assert parts == dict(choices=3, graded=2, units=0, closes=1)

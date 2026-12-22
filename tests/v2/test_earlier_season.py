import pandas as pd
import pytest

from ullebets_v2.ev_model.earlier_season import SPLIT, partition, settle_history


def test_v1_boundary_and_identity_exclusions_do_not_change_source():
    old = pd.DataFrame(dict(match_key=["a", "b"], start=[SPLIT - 10801, SPLIT - 10800], available=2 * SPLIT))
    seed = pd.DataFrame([dict(match_key="c", start=SPLIT + 1200, observed=SPLIT, day=SPLIT)])
    before, after = partition(old, seed, {"new"})
    assert before.match_key.tolist() == ["a"] and after.match_key.tolist() == ["b"]
    assert before.available.iloc[0] == SPLIT - 1 and after.available.iloc[0] == SPLIT
    assert (old.available == 2 * SPLIT).all()
    for key in ["a", "c"]:
        with pytest.raises(ValueError):
            partition(old, seed, {key})


def test_price_pair_is_used_only_after_selecting_the_correct_side():
    scores = pd.DataFrame(dict(key=["x", "y"], stat="cornerKicks", match_key="a",
                               decision=[30, 40], start=1200, train_end=10, day=20,
                               odds=1.9, under=2., candidate=[.35, .9], control=[.6, .7], y=0))
    close = pd.DataFrame([dict(key="x", closing_time=600, closing_odds=2., under_time=600, close_under=1.8)])
    first = settle_history(scores, close, "candidate").iloc[0]
    assert first.key == "x" and first.profit == 1
    assert first.historical_clv == pytest.approx(2 / 1.8 - 1)
    other = settle_history(scores, close, "control").iloc[0]
    assert other.profit == -1 and other.historical_clv == pytest.approx(-.05)
    missing = settle_history(scores, close.assign(under_time=1000), "candidate").iloc[0]
    assert pd.isna(missing.historical_clv) and missing.profit == first.profit

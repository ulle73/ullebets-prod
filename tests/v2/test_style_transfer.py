import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.style_transfer import DAY, SPLIT, STATS, first_prices, transfer


def prices():
    return pd.DataFrame([
        dict(match_key=str(i), stat=stat, period="ALL", scope="home", observed=SPLIT,
             start=SPLIT + DAY, available=SPLIT + DAY * 2, odds=2.,
             under=2. if stat == "cornerKicks" else np.nan, line=4.5,
             latest_input=SPLIT - 1, signal=float(i % 3), delta=float(i % 7),
             decision=SPLIT, y=i % 2, total=0.)
        for stat in STATS for i in range(60)])


def test_balance_only_the_earliest_instant():
    first = prices().iloc[[0]].assign(odds=1.5)
    extra = first.assign(line=3.5)
    later = first.assign(odds=2., line=5.5, observed=SPLIT + 1)
    choice = first_prices(pd.concat([first, later, extra], ignore_index=True))
    assert choice.line.tolist() == [3.5]
    with pytest.raises(ValueError, match="window"):
        first_prices(first.assign(observed=SPLIT - 1))


def test_fixed_calibration_rejects_late_evidence_and_unseen_labels_do_not_change_it():
    seed = first_prices(prices())
    day = SPLIT + 3 * DAY
    test = seed[seed.match_key == "1"].assign(day=day, observed=day, decision=day, created=day,
                                             match_key="fresh", start=day + DAY)
    prior = transfer(seed, test.drop(columns=["y", "available"]))
    other = transfer(seed, test.assign(y=0, available=day + 2 * DAY))
    np.testing.assert_allclose(prior.candidate, other.candidate)
    assert prior.train_end.max() < day
    with pytest.raises(ValueError, match="training"):
        transfer(seed.assign(available=day), test)
    with pytest.raises(ValueError, match="features"):
        transfer(seed, test.assign(latest_input=day))

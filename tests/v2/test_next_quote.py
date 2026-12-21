import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.next_quote import DAY, calibrate, forecast, sequences
from ullebets_v2.ev_model.ordinal import curves
from ullebets_v2.ev_model.price_coherence import select


def quotes(i, late=True):
    return pd.DataFrame([
        dict(match_key=str(i), event_id=i, start=i * DAY + 3600, stat="totalShots",
             observed=i * DAY + seconds, decision=i * DAY + seconds + 1,
             key=f"{i}-{seconds}-{j}", scope="all", line=j + .5, offer=str(j),
             odds=price, under=np.nan)
        for seconds, prices in [(0, (1.2, 2.)), (3300, (1.3, 1.9))]
        if late or not seconds
        for j, price in enumerate(prices)
    ])


def history():
    return pd.concat([quotes(i) for i in range(1, 31)], ignore_index=True)


def test_same_event_line_and_strict_later_time_required():
    frame = quotes(1)
    np.testing.assert_allclose(sequences(frame).next_price, [1 / 1.3, 1 / 1.9])
    for column in ["event_id", "offer", "scope", "start"]:
        changed = frame.copy()
        changed.loc[2:, column] = {"event_id": 10, "offer": "other", "scope": "home",
                                   "start": DAY + 7200}[column]
        assert sequences(changed).next_price.isna().all()
    frame.loc[2:, "observed"] = DAY + 1
    assert sequences(frame).next_price.isna().all()


def test_next_price_and_disappearance_do_not_change_forecast_or_selection():
    paired = forecast(pd.concat([history(), quotes(31)]))
    gone = forecast(pd.concat([history(), quotes(31, late=False)]))
    assert len(gone) == len(paired) == 2
    assert paired.next_price.notna().all() and gone.next_price.isna().all()
    np.testing.assert_allclose(gone.shifted, paired.shifted)
    assert (gone.move_end < gone.day).all() and gone.shifted.is_monotonic_decreasing
    assert len(select(gone.assign(candidate=gone.shifted))) == 1
    with pytest.raises(ValueError, match="Insufficient"):
        forecast(history())


def test_calibration_only_after_grade_release():
    old = curves(quotes(0, late=False)).assign(available=20000, y=[1., 0.])
    live = pd.concat([history(), quotes(31), quotes(32)])
    predicted = forecast(live)
    graded = curves(live).assign(h=1, a=0, available=32 * DAY, y=0.)
    graded.loc[graded.match_key == "31", "available"] = 32 * DAY - 1
    graded.loc[graded.match_key == "32", "available"] = 33 * DAY
    baseline = calibrate(old, graded, predicted)
    graded.loc[graded.match_key == "31", "y"] = 1.
    changed = calibrate(old, graded, predicted)
    np.testing.assert_allclose(baseline.candidate[:2], changed.candidate[:2])
    assert not np.allclose(baseline.candidate[2:], changed.candidate[2:])
    with pytest.raises(ValueError, match="release"):
        calibrate(old, graded.assign(available=graded.start), predicted)


def test_ambiguous_decision_and_duplicate_quote_rejected():
    rows = quotes(4)
    with pytest.raises(ValueError, match="identity"):
        sequences(pd.concat([rows, rows]))
    rows.loc[0, "decision"] += 1
    with pytest.raises(ValueError, match="timing"):
        sequences(rows)

import numpy as np
import pandas as pd
import pytest

from ullebets_v2.ev_model.closing_transfer import DAY, archive_prices, forecast, movement


def sources():
    rows, counts = [], []
    for i in range(60):
        start = (i + 1) * DAY
        meta = dict(match_key=str(i), home="H", away="A", start=start, period="1ST")
        counts.append(dict(meta, stat="cornerKicks", h=3 + i % 2, a=1, available=start + DAY))
        for side in ("over", "under"):
            rows.append(dict(meta, direction=side, odds=1.8 if side == "over" else 2.,
                             scope="total", line_value=4.5, observed=start - 3600,
                             event_id=str(i), stat_key="cornerKicks", closing_time=start - 600,
                             closing_odds=1.7 if side == "over" else 2.1))
    return pd.DataFrame(rows), pd.DataFrame(counts)


def current():
    return pd.DataFrame([dict(match_key="future", stat="cornerKicks", start=90 * DAY, period="1ST",
                              observed=89 * DAY, created=89 * DAY + 10, scope="all", line=4.5,
                              odds=1.8, under=2., key="future-key")])


def test_two_sided_quotes_require_synchronous_odds_but_no_future_close():
    rows, counts = sources()
    rows.loc[0, "observed"] += 1
    rows.loc[2, "closing_time"] += 1
    rows.loc[4, ["closing_time", "closing_odds"]] = np.nan
    frame = archive_prices(rows, counts)
    assert len(frame) == 59 and frame.target.count() == 57
    assert frame.target.dropna().iloc[0] == pytest.approx(2.1 / 3.8)
    rows.loc[6, "closing_time"] += 400
    with pytest.raises(ValueError, match="receipts"):
        archive_prices(rows, counts)


def test_movement_forecast_is_frozen_before_validation_labels_and_prices():
    history = archive_prices(*sources())
    prices = current()
    one = forecast(history, prices)
    two = forecast(history, prices.assign(y=1., closing_odds=1.2, available=91 * DAY))
    assert one.shifted.iloc[0] == pytest.approx(2.1 / 3.8)
    assert one.price.iloc[0] == pytest.approx(2 / 3.8)
    assert one.candidate.tolist() == two.candidate.tolist()
    assert one.control.tolist() == two.control.tolist()
    assert forecast(history, prices.assign(created=90 * DAY - 900)).empty
    with pytest.raises(ValueError, match="Insufficient"):
        forecast(history.iloc[:49], prices)


def test_single_sided_break_even_and_match_weighting():
    rows, counts = sources()
    rows = rows[rows.direction == "over"].assign(stat_key="totalShots", period="ALL", scope="home")
    counts = counts.assign(stat="totalShots", period="ALL")
    history = archive_prices(rows, counts).assign(price=1 / 1.8)
    history.loc[0, "target"] = .7
    batch = history.iloc[2:4]
    assert history.target.iloc[1] == pytest.approx(1 / 1.7)
    quotes = current().assign(stat="totalShots", period="ALL", under=None)
    assert forecast(history, quotes).price.iloc[0] == pytest.approx(1 / 1.8)
    repeated = pd.concat([history, history.iloc[:1]], ignore_index=True)
    assert movement(repeated, batch) == pytest.approx(movement(history, batch))


@pytest.mark.parametrize("changes", [dict(match_key="0"), dict(period="2ND"), dict(created=90 * DAY),
                                     dict(observed=61 * DAY)])
def test_wrong_or_late_inputs_fail(changes):
    with pytest.raises(ValueError, match="boundary"):
        forecast(archive_prices(*sources()), current().assign(**changes))

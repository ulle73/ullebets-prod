import math

import pandas as pd
import pytest
from scipy.special import gammainc

from ullebets_v2.ev_model.conditional_dispersion import DAY, features


def line(key, *, day=1, home="X", away="Y", release=2, count=5, scope="home", rate=4.):
    price = gammainc(4, rate)
    if release is None:
        count = None
    return dict(match_key=key[0], key=key, stat="totalShots", period="ALL", scope=scope,
                home=home, away=away, start=(day + .5) * DAY, observed=day * DAY + 10,
                day=day * DAY, decision=day * DAY + 20, available=release * DAY if release else None,
                h=count, a=0, line=3.5, price=price, odds=1 / price, under=None,
                y=float(count > 3.5) if count is not None else None)


def test_one_first_price_and_strict_release():
    prior = line("a")
    other = {**line("a2", rate=5.), "observed": DAY + 12}
    pending = line("b", day=2, release=None)
    after = line("c", day=3, release=None)
    rows = features(pd.DataFrame([prior, other, pending, after])).set_index("key")
    assert rows.loc["b", "latest_input"] == 0
    assert rows.loc["c", "latest_input"] == 2 * DAY
    w = 2 ** (-1.5 / 180)
    assert rows.loc["c", "bias"] == pytest.approx(.5 * w / (10 + w))
    assert rows.loc["c", "excess"] == pytest.approx(-w / (10 + w))
    assert rows.loc["c", "interaction"] == pytest.approx(rows.loc["c", "excess"] * math.log(prior["price"] / (1 - prior["price"])))


def test_attack_allowance_and_total_are_separate():
    rows = features(pd.DataFrame([line("a"), line("b", day=3, release=None, away="Z"),
                                   line("c", day=3, release=None, home="Z"),
                                   line("d", day=3, release=None, scope="all"),
                                   line("e", day=3, release=None, home="Y", away="X")])).set_index("key")
    assert rows.loc["b", "bias"] == rows.loc["c", "bias"] > 0
    assert rows.loc["d", "bias"] == rows.loc["e", "bias"] == 0


def test_bad_release_and_count_are_rejected():
    for change in (dict(available=DAY), dict(y=0), dict(h=4.5)):
        with pytest.raises(ValueError):
            features(pd.DataFrame([{**line("a"), **change}]))

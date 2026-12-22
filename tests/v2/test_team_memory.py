import numpy as np
import pandas as pd
import pytest

from tests.v2.test_closing_transfer import current, sources
from ullebets_v2.ev_model.closing_transfer import DAY, archive_prices
from ullebets_v2.ev_model.team_memory import calibrate, earlier, forecast, posterior, profiles


def test_single_game_role_covariance_and_gaussian_conditioning():
    for role, cross in [(0, .2), (1, .16)]:
        shift, var = posterior(np.array([0]), np.array([0]), role, np.array([[1., -2.]]))
        np.testing.assert_allclose(shift, np.array([1., -2.]) * cross / 1.2)
        assert var == pytest.approx(.2 - cross ** 2 / 1.2)


def test_roles_reversed_after_centering_and_empty_history_has_prior():
    _, data = sources()
    old = data.iloc[:2].copy()
    old.loc[1, ["home", "away"]] = ["X", "Y"]
    get = profiles(old)
    _, home, _, _, _ = get("H", 0, 20 * DAY, 10 * DAY, 120)
    _, away, _, _, _ = get("A", 1, 20 * DAY, 10 * DAY, 120)
    assert home[0] < 0
    np.testing.assert_allclose(away, home[::-1])
    _, shift, var, n, _ = get("H", 0, 200 * DAY, 199 * DAY, 120)
    assert n == 0 and var == .2
    np.testing.assert_allclose(shift, [0, 0])
    assert get("H", 0, 200 * DAY, 199 * DAY, np.inf)[3] == 1
    with pytest.raises(ValueError, match="history"):
        profiles(pd.concat([old, old]))


def test_cutoff_and_cap_are_strict_and_independent_of_future_values():
    _, counts = sources()
    extra = counts.iloc[:3].copy()
    extra["match_key"] = ["x", "y", "z"]
    extra[["available", "start"]] += 60 * DAY
    frame = pd.concat([extra, counts])
    get = profiles(frame)
    assert get("A", 1, 100 * DAY, 62 * DAY, np.inf)[3:] == (60, 61 * DAY)
    assert get("A", 1, 100 * DAY, 64 * DAY, np.inf)[3:] == (60, 63 * DAY)
    assert get("A", 1, 100 * DAY, 30 * DAY, np.inf)[3] == 28


def test_walk_forward_uses_only_released_inputs_and_known_grades():
    raw, old = sources()
    seed = archive_prices(raw, old)
    warm = old.iloc[:1].assign(match_key="warm", start=-2 * DAY, available=-DAY)
    old = pd.concat([old, warm], ignore_index=True)
    first = current().assign(home="H", away="A", available=91 * DAY, h=5., a=1., y=1.)
    later = first.assign(match_key="second", key="two", observed=91 * DAY, created=91 * DAY + 10,
                         start=92 * DAY, available=np.nan, y=np.nan, h=np.nan, a=np.nan)
    last = later.assign(match_key="third", key="three", observed=200 * DAY, created=200 * DAY + 10,
                        start=201 * DAY)
    batch = pd.concat([first, later, last], ignore_index=True)
    result = forecast(seed, batch, old=old, live=first.to_dict("records"))
    assert result.train_matches.tolist() == [60, 60, 61]
    assert result.latest_input.tolist() == [61 * DAY, 61 * DAY, 91 * DAY]
    assert result.control_games.tolist() == [120, 120, 2]
    assert result.candidate_games.tolist() == [120, 120, 120]
    different = forecast(seed, batch, old=old, live=first.assign(h=12.).to_dict("records"))
    np.testing.assert_allclose(result.candidate[:2], different.candidate[:2])
    assert result.candidate.iloc[2] != pytest.approx(different.candidate.iloc[2])


def test_earlier_season_enforces_disjoint_warmup_and_ignores_closes():
    raw, old = sources()
    seed = archive_prices(raw, old)
    warm = old.iloc[:1].assign(match_key="warm", start=-2 * DAY, available=-DAY)
    old = pd.concat([old, warm], ignore_index=True)
    with pytest.raises(ValueError, match="universe"):
        earlier(seed, old, {"warm"})
    scored, _ = earlier(seed, old, set())
    assert scored.train_matches.tolist() == list(range(50, 59))
    assert (scored.latest_input < scored.day).all() and (scored.train_end < scored.day).all()
    assert "closing_odds" not in scored
    other, _ = earlier(seed.assign(closing_odds=12., target=.08), old, set())
    np.testing.assert_allclose(scored.candidate, other.candidate)


def test_opening_only_trains_once_per_scope_but_still_scores_later_receipts():
    raw, old = sources()
    seed = archive_prices(raw, old)
    warm = old.iloc[:1].assign(match_key="warm", start=-2 * DAY, available=-DAY)
    scored, _ = earlier(seed, pd.concat([old, warm], ignore_index=True), set())
    prior = scored.iloc[:1].copy()
    priors = pd.concat([prior.assign(match_key=f"old-{i}") for i in range(50)], ignore_index=True)
    future = scored.iloc[2:].assign(candidate=-1., control=-1.)
    repeat = future.iloc[:1].assign(key="again", observed=lambda x: x.observed + 300,
                                    decision=lambda x: x.decision + 300, candidate_gap=5.)
    batch = pd.concat([future, repeat], ignore_index=True)
    expected = calibrate(future, prior=priors)
    first = calibrate(batch, prior=priors, opening_only=True)
    assert first.key.tolist() == batch.key.tolist() and (first.candidate > 0).all()
    np.testing.assert_allclose(first.candidate.iloc[:-1], expected.candidate, atol=1e-8)
    assert not np.allclose(first.candidate, calibrate(batch, prior=priors).candidate)
    batch.loc[0, "available"] = np.nan
    with pytest.raises(ValueError, match="fixture release"):
        calibrate(batch, prior=priors, opening_only=True)

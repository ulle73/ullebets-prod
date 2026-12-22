from datetime import timedelta

import pytest

from tests.v2.test_shot_calibration import NOW, fit, train
from ullebets_v2.ev_model import adaptive, shot_calibration as shots
from ullebets_v2.ev_model.shot_support import sensitivity, support, weighted_groups


def test_repeated_prices_share_one_fixtures_weight_across_stats():
    def item(key, stat, days):
        return dict(match_key=key, stat_key=stat), 1, NOW - timedelta(days=days)

    a, b = shots.STATS
    groups = {"x": [item("x", a, 1)] * 3 + [item("x", b, 1)], "y": [item("y", a, 46)]}
    result = support(weighted_groups(groups, NOW))
    assert result[a]["rows"] == 4 and result[a]["matches"] == 2
    assert result[a]["largest_share"] == pytest.approx(.6)
    assert result[a]["effective"] == pytest.approx(1 / (.6 ** 2 + .4 ** 2))
    assert result[b]["weight_fraction"] == pytest.approx(1 / 6)
    assert result[b]["effective"] == 1
    with pytest.raises(ValueError):
        weighted_groups({"z": groups["y"]}, NOW)
    moved = {"x": [item("x", a, 1), item("x", a, 2)]}
    with pytest.raises(ValueError):
        weighted_groups(moved, NOW)
    parent = weighted_groups(moved, NOW, parent=True)
    assert sum(w for _, _, w in parent["x"]) == pytest.approx(2 ** (-1 / 45))


def test_refit_requires_frozen_sample_and_coefficient_reproduction():
    data = train(101, repeat=True)
    model = dict(fit(*data), _id="example")
    groups, evidence = adaptive.training_samples(*data, cutoff=NOW, artifact_sha="abc", version=shots.VERSION)
    result = sensitivity(groups, evidence, model)
    assert result["omitted"] == 101
    assert result["support"]["totalShots"]["supported_deletions"] == 101
    assert len(result["deletion_ranges"]["totalShots"]) == 2
    with pytest.raises(ValueError, match="coefficients"):
        sensitivity(groups, evidence, dict(model, control=[99., 0.]))
    with pytest.raises(ValueError, match="membership"):
        sensitivity(groups, {}, model)

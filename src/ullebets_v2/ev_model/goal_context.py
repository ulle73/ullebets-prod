"""090. Ex ante time spent leading or trailing from separate goal markets."""
import math

import numpy as np
from scipy.special import gammaincinv
from scipy.stats import skellam

from ullebets_v2.ev_model.market_dominance import three_way
from ullebets_v2.ev_model.player_signal import compare
from ullebets_v2.ev_model.team_strength import STATS

RESULT = 1001159858
GOALS = 1001159926


def context(offers, roles):
    share = three_way(offers, roles, RESULT)
    rows = [o for o in offers if o["criterion"] == GOALS and o["kind"] == 6
            and o["lifetime"] == "FULL_TIME" and "OFFERED_PREMATCH" in o["tags"]
            and "MAIN_LINE" in o["tags"]]
    if share is None or len(rows) != 1 or len(rows[0]["outcomes"]) != 2:
        return None
    pair = {p["type"]: p for p in rows[0]["outcomes"]}
    if set(pair) != {"OT_OVER", "OT_UNDER"}:
        return None
    over, under = pair["OT_OVER"], pair["OT_UNDER"]
    line = over["line"]
    if (not line or line < 500 or line % 1000 != 500 or line != under["line"]
            or any(p["status"] != "OPEN" or p.get("participantId") is not None
                   or not p["odds"] or not math.isfinite(p["odds"]) or p["odds"] <= 1000
                   for p in pair.values())):
        return None
    tail = under["odds"] / (over["odds"] + under["odds"])
    return dict(home_share=share, intensity=gammaincinv(line // 1000 + 1, tail))


def paths(receipts):
    """Solve the increasing draw-split win probability by vector bisection."""
    mu = receipts.intensity.to_numpy()
    share = receipts.home_share.to_numpy()
    minimum = .5 * np.exp(-mu)
    valid = (mu > 0) & np.isfinite(mu) & (share > minimum) & (share < 1 - minimum)
    mu, share = mu[valid], share[valid]
    low, high = np.zeros_like(mu), mu.copy()
    for _ in range(40):
        h = (low + high) / 2
        score = skellam.sf(0, h, mu - h) + .5 * skellam.pmf(0, h, mu - h)
        low = np.where(score < share, h, low)
        high = np.where(score >= share, h, high)
    if not np.allclose(score, share, atol=1e-9, rtol=0):
        raise ValueError("Failed to recover result odds")
    t = (np.arange(90) + .5) / 90
    home, away = h[:, None] * t, (mu - h)[:, None] * t
    ahead = skellam.sf(0, home, away).mean(axis=1)
    behind = skellam.cdf(-1, home, away).mean(axis=1)
    return receipts[valid].assign(home_intensity=h, away_intensity=mu - h,
                                  nonlevel=ahead + behind, home_pressure=behind - ahead)


def replay(frame):
    if (not frame.nonlevel.between(0, 1).all()
            or (frame.home_pressure.abs() > frame.nonlevel).any()):
        raise ValueError("Invalid expected game state")
    sign = np.select([frame.scope == "home", frame.scope == "away"], [1., -1.], default=0.)
    data = frame.assign(total=(frame.scope == "all").astype(float), decision=frame.created,
                        lead=np.log1p((frame.start - frame.created) / 3600),
                        pressure=sign * frame.home_pressure)
    return compare(data, targets=STATS, indicators=["intercept", "total"],
                   base=["log_price", "lead", "signal"],
                   extra=["intensity", "nonlevel", "pressure"])

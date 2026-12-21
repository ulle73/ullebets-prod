"""094. Infer marginal team corners from match totals and handicaps."""
import math

import numpy as np
from scipy.optimize import minimize
from scipy.special import logit
from scipy.stats import poisson

from ullebets_v2.ev_model.player_signal import compare
from ullebets_v2.ev_model.team_strength import DAY

TOTAL = 1001159897
HANDICAP = 1002483456
COUNTS = np.arange(31)
HOME, AWAY = np.indices((len(COUNTS), len(COUNTS)))


def log_prior(archive, first_day):
    if (archive.match_key.duplicated().any() or archive.empty
            or not archive.stat.eq("cornerKicks").all() or not (archive.available < first_day).all()
            or not archive[["h", "a"]].isin(COUNTS).all().all()):
        raise ValueError("Invalid archive or cutoff")
    table = np.zeros_like(HOME, dtype=float)
    np.add.at(table, (archive.h.astype(int), archive.a.astype(int)), 1)
    smooth = poisson.pmf(HOME, archive.h.mean()) * poisson.pmf(AWAY, archive.a.mean())
    if not (smooth > 0).all():
        raise ValueError("Degenerate corner archive")
    return np.log(.99 * table / table.sum() + .01 * smooth / smooth.sum()).ravel()


def margins(offers, roles):
    totals, spreads = {}, {}
    for offer in offers:
        code = offer["criterion"]
        if (code not in (TOTAL, HANDICAP) or "OFFERED_PREMATCH" not in offer["tags"]
                or offer["lifetime"] != "FULL_TIME"):
            continue
        prices = offer["outcomes"]
        if any(p["status"] != "OPEN" or not p["odds"] or not math.isfinite(p["odds"])
               or p["odds"] <= 1000 for p in prices):
            continue
        sides = {p["type"]: p for p in prices}
        levels = {p["line"] for p in prices}
        if len(levels) != 1 or None in levels or len(sides) != len(prices):
            return None
        line = levels.pop()
        p = {k: 1000 / v["odds"] for k, v in sides.items()}
        mass = sum(p.values())
        if code == TOTAL:
            if (offer["kind"] != 6 or set(sides) != {"OT_OVER", "OT_UNDER"}
                    or any(v.get("participantId") is not None for v in prices)
                    or line % 1000 != 500 or not 0 < line < 60000):
                continue
            if line in totals:
                return None
            totals[line] = p["OT_OVER"] / mass
        else:
            if (offer["kind"] != 11 or set(sides) != {"OT_ONE", "OT_TWO", "OT_CROSS"}
                    or roles.get(sides["OT_ONE"]["participantId"]) != "home"
                    or roles.get(sides["OT_TWO"]["participantId"]) != "away"
                    or sides["OT_CROSS"].get("participantId") is not None
                    or line % 1000 != 0 or abs(line) >= 30000 or line in spreads):
                return None
            spreads[line] = (p["OT_ONE"] / mass, 1 - p["OT_TWO"] / mass)
    if min(len(totals), len(spreads)) < 3:
        return None
    return totals, spreads


def constraints(totals, spreads):
    rows, target = [], []
    for line, p in sorted(totals.items()):
        rows.append(HOME + AWAY > line / 1000)
        target.append(p)
    for line, pair in sorted(spreads.items()):
        diff = HOME - AWAY + line // 1000
        # Both >0 and >=0 are needed since a draw is a separate outcome.
        rows.extend([diff > 0, diff >= 0])
        target.extend(pair)
    return np.asarray(rows, dtype=float).reshape(len(rows), -1), np.array(target)


def distribution(prior, matrix, target):
    """Dual of KL(p || prior) + ||A p - target||² / (2 * sigma²)."""
    penalty = .02 ** 2

    def probabilities(theta):
        eta = prior + theta @ matrix
        peak = eta.max()
        weights = np.exp(eta - peak)
        mass = weights.sum()
        return weights / mass, peak + np.log(mass)

    def loss(theta):
        p, normalizer = probabilities(theta)
        value = normalizer - target @ theta + .5 * penalty * (theta @ theta)
        return value, matrix @ p - target + penalty * theta

    opt = minimize(loss, np.zeros(len(target)), method="L-BFGS-B", jac=True,
                   options={"ftol": 1e-12, "gtol": 1e-8, "maxiter": 500})
    if not opt.success or not np.isfinite(opt.x).all() or np.max(np.abs(opt.jac)) > 1e-5:
        raise ValueError(f"Unresolved corner distribution: {opt.message}")
    return probabilities(opt.x)[0].reshape(HOME.shape)


def project(prior, markets):
    totals, spreads = markets
    full = distribution(prior, *constraints(totals, spreads))
    simple = distribution(prior, *constraints(totals, {}))

    def tails(table):
        return {side: np.cumsum(table.sum(axis=axis)[::-1])[::-1]
                for side, axis in (("home", 1), ("away", 0))}

    return tails(simple), tails(full)


def replay(frame):
    if (not frame.scope.isin(["home", "away"]).all() or not frame.stat.eq("cornerKicks").all()
            or not frame.line.between(.5, 29.5).all() or not (frame.line % 1 == .5).all()):
        raise ValueError("Invalid corner target")
    base = logit(frame.simple.clip(1e-6, 1 - 1e-6))
    joint = logit(frame.joint.clip(1e-6, 1 - 1e-6))
    data = frame.assign(is_home=(frame.scope == "home").astype(float), day=frame.observed // DAY * DAY,
                        decision=frame.created, signal=base - logit(frame.price), delta=joint - base)
    return compare(data, targets=["cornerKicks"], indicators=["intercept", "is_home"],
                   base=["log_price", "signal"], extra=["delta"])

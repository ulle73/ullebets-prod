"""Team counts with the goal odds as a full partner: the odds explain first, team style explains what is left.

Three layers, all refitted on results and odds known before the day:
  strength  team ratings for expected goals, learned from the closing odds of EARLIER matches (xG where a match lacks odds)
  guess     what the closing odds of the coming match will say: today's odds weighed with the ratings
  style     count = level + league and venue + function of the expected goals + attack and concede deviation per team
A match's own closing odds are never used for its own forecast, only later, when the match is history.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.linalg import cho_factor, cho_solve

from ullebets_v2.ev_model.research import bench
from ullebets_v2.ev_model.research.core import DAY, RELEASE, STATS

SANE = .15   # largest believable margin on 1X2
MID = .25    # log expected goals are centred here
LATE = 12    # hours: Kambi odds closer than this to kickoff are used as they are

sup, tot = (lambda v: v[..., 0] - v[..., 1]), (lambda v: v[..., 0] + v[..., 1])
back = lambda s, t: np.column_stack([(t + s) / 2, (t - s) / 2])
pair = lambda m, name: m[[f"h_{name}", f"a_{name}"]].to_numpy(float)


@lru_cache(maxsize=1)
def tables():
    """matches (at least one known team, sorted by time) with xG and closing odds, and jobs with the odds known on the day."""
    m = bench.load("matches")
    m = m[m.league != "other"].sort_values(["start", "match_key"], ignore_index=True)
    s = bench.load("stats")
    x = s[(s.period == "ALL") & (s.key == "expectedGoals")].drop_duplicates("match_key").set_index("match_key")
    m["h_xg"], m["a_xg"] = m.match_key.map(x.home), m.match_key.map(x.away)
    g = bench.load("goals").merge(m[["match_key", "start"]], on="match_key")
    g = g[g.margin.between(0, SANE)]
    live = g[(g.kind == "kambi") & (g.observed <= g.start - 300)].sort_values("observed")
    last = pd.concat([g[g.kind == "ref_close"], live.drop_duplicates("match_key", keep="last")]).drop_duplicates("match_key").set_index("match_key")
    first = g[g.kind == "ref_open"].set_index("match_key")
    for side, k in (("h", "gh"), ("a", "ga")):
        m[f"{side}_close"], m[f"{side}_open"] = np.log(m.match_key.map(last[k])), np.log(m.match_key.map(first[k]))
    j = bench.load("jobs")
    j["i"] = j.match_key.map(pd.Series(np.arange(len(m)), index=m.match_key))
    j = j.dropna(subset=["i"]).astype(dict(i=int)).reset_index(drop=True)
    now = bench.load("goals_jobs")
    now = now[(now.kind == "kambi") | now.match_key.isin(first.index)]
    seen = live.assign(lead=(live.start - live.observed) / 3600).drop_duplicates(["match_key", "gh", "ga"])[["match_key", "gh", "ga", "lead"]]
    now = now[["match_key", "day", "gh", "ga", "kind"]].merge(seen, on=["match_key", "gh", "ga"], how="left")
    j = j.merge(now, on=["match_key", "day"], how="left")
    j["h_now"], j["a_now"] = np.log(j.gh), np.log(j.ga)
    pairs = live.assign(lead=(live.start - live.observed) / 3600)
    pairs["i"] = pairs.match_key.map(pd.Series(np.arange(len(m)), index=m.match_key))
    late = pairs[pairs.lead <= LATE].drop_duplicates("match_key", keep="last").set_index("match_key")
    pairs = pairs[(pairs.lead > LATE) & pairs.match_key.isin(late.index)].copy()
    pairs["h_late"], pairs["a_late"] = np.log(pairs.match_key.map(late.gh)), np.log(pairs.match_key.map(late.ga))
    pairs["h_now"], pairs["a_now"] = np.log(pairs.gh), np.log(pairs.ga)
    return m, j.drop(columns=["gh", "ga"]), pairs.reset_index(drop=True)


def interleave(v):
    """(matches, 2) -> rows home, away, home, away ..."""
    return np.asarray(v, float).ravel()


@lru_cache(maxsize=1)
def design():
    """Sparse rows 2i (home) and 2i+1 (away): [venue 2 | league x venue 2L] and [attack T | concede T]."""
    m, _, _ = tables()
    teams, leagues = pd.Index(np.unique(np.r_[m.home, m.away])), pd.Index(np.unique(m.league))
    n, T, L = len(m), len(teams), len(leagues)
    home, away, league = teams.get_indexer(m.home), teams.get_indexer(m.away), leagues.get_indexer(m.league)
    row, venue = np.arange(2 * n), np.tile([0, 1], n)
    one, own, other = np.ones(2 * n), np.column_stack([home, away]).ravel(), np.column_stack([away, home]).ravel()
    make = lambda column, width: sparse.csr_matrix((one, (row, column)), shape=(2 * n, width))
    level = sparse.hstack([make(venue, 2), make(2 + venue * L + np.repeat(league, 2), 2 + 2 * L)[:, 2:]], format="csr")
    return dict(level=level, attack=make(own, T), concede=make(other, T), own=own, other=other, venue=venue, T=T, L=L, n=n, teams=teams, leagues=leagues)


def newton(x, y, weight, ridge, beta, gauss=None, iterations=25, tolerance=1e-6):
    """Weighted Poisson (least squares on rows marked gauss) with a ridge per column towards zero."""
    diagonal, ridge, xt = np.arange(x.shape[1]), ridge + 1e-8, x.T.tocsr()
    for _ in range(iterations):
        eta = x @ beta
        rate = np.exp(np.minimum(eta, 6.))
        curve, error = (rate, rate - y) if gauss is None else (np.where(gauss, 1., rate), np.where(gauss, eta, rate) - y)
        hessian = (xt @ x.multiply((weight * curve)[:, None]).tocsr()).toarray()
        hessian[diagonal, diagonal] += ridge
        step = cho_solve(cho_factor(hessian, overwrite_a=True, check_finite=False), xt @ (weight * error) + ridge * beta, check_finite=False)
        beta = beta - step * min(1., 1. / max(np.abs(step).max(), 1e-12))
        if np.abs(step).max() < tolerance:
            break
    return beta


def blocks(days, step):
    return np.asarray(days) // (step * DAY) * step * DAY


def strengths(cutoffs, half_life=40, odds_sd=.15, strong_sd=.5, open_sd=.2, league_sd=.3, xg_noise=.5) -> dict:
    """Ratings per refit moment. Team parameters: S (scores more, concedes less) and T (more goals at both ends)."""
    m, _, _ = tables()
    d = design()
    x = sparse.hstack([d["level"], d["attack"] - d["concede"], d["attack"] + d["concede"]], format="csr")
    close, xg, start = pair(m, "close"), pair(m, "xg"), m.start.to_numpy()
    odds, seen = np.isfinite(close).all(1), np.isfinite(xg).all(1)
    first = interleave(np.where(odds[:, None], close, np.nan_to_num(xg)))
    ridge = np.r_[0., 0., np.full(2 * d["L"], league_sd ** -2.), np.full(d["T"], strong_sd ** -2.), np.full(d["T"], open_sd ** -2.)]
    beta, out = np.r_[.3, .1, np.zeros(x.shape[1] - 2)], {}
    for c in np.unique(cutoffs):
        n = np.searchsorted(start, c - RELEASE)
        decay = np.exp2((start[:n] - c) / (half_life * DAY))
        both = np.flatnonzero(np.repeat(odds[:n] & seen[:n], 2))
        weight = np.repeat(decay * np.where(odds[:n], odds_sd ** -2., seen[:n] / 1.), 2)
        beta = newton(sparse.vstack([x[:2 * n], x[both]], format="csr"), np.r_[first[:2 * n], interleave(xg)[both]], np.r_[weight, np.repeat(decay, 2)[both] / xg_noise],
                      ridge, beta, gauss=np.r_[np.repeat(odds[:n], 2), np.zeros(len(both), bool)])
        out[c] = beta
    return dict(beta=out, x=x)


def rated(s, cutoff, index) -> np.ndarray:
    """Log expected goals according to the ratings at a refit moment, (len(index), 2)."""
    index = np.asarray(index)
    return np.column_stack([s["x"][2 * index + v] @ s["beta"][cutoff] for v in (0, 1)])


def guess(jobs, s, step, trust=1.) -> np.ndarray:
    """Expected closing log goals per job. The weights of today's odds and the ratings are learned on earlier matches, supremacy and total apart.

    Opening odds against ref_close, and Kambi more than 12 hours ahead against Kambi close to kickoff. Later Kambi odds are kept.
    """
    m, _, pairs = tables()
    start, cut = m.start.to_numpy(), blocks(jobs.day, step)
    rating = np.full((len(jobs), 2), np.nan)
    for c in np.unique(cut):
        k = np.flatnonzero(cut == c)
        rating[k] = rated(s, c, jobs.i.to_numpy()[k])
    out, now = rating.copy(), pair(jobs, "now")
    # Learning rows: the rating of a past match is the one that was made before it.
    past = np.full((len(m), 2), np.nan)
    kick = jobs.kickoff.to_numpy()
    past[jobs.i.to_numpy()[kick]] = rating[kick]
    known, opened = pair(m, "close"), pair(m, "open")
    ref = np.flatnonzero(np.isfinite(known).all(1) & np.isfinite(opened).all(1) & np.isfinite(past).all(1))
    live = pairs[np.isfinite(past[pairs.i]).all(1)].sort_values("start")
    sets = dict(ref_open=(start[ref], opened[ref], past[ref], known[ref], np.ones(len(ref))),
                kambi=(live.start.to_numpy(), pair(live, "now"), past[live.i], pair(live, "late"), 1 / live.groupby("match_key").i.transform("size").to_numpy(float)))
    weights = {}
    for kind, (when, a, r, y, w) in sets.items():
        use = (jobs.kind == kind).to_numpy() & np.isfinite(now).all(1) & ~((jobs.kind == "kambi") & (jobs.lead <= LATE)).to_numpy()
        for c in np.unique(cut[use]):
            k, n, made = np.flatnonzero(use & (cut == c)), np.searchsorted(when, c - RELEASE), []
            for f, prior in ((sup, (.7, .3)), (tot, (.5, .5))):
                z = np.column_stack([np.ones(n), f(a[:n]), f(r[:n])])
                p = np.diag([.01, 1., 1.]) * trust
                b = np.linalg.solve(z.T @ (z * w[:n, None]) + p, z.T @ (w[:n] * f(y[:n])) + p @ np.r_[0., prior])
                made.append(b[0] + b[1] * f(now[k]) + b[2] * f(rating[k]))
                weights[kind, f is sup] = b.round(2)
            out[k] = back(*made)
    late = ((jobs.kind == "kambi") & (jobs.lead <= LATE)).to_numpy()
    out[late] = now[late]
    return out, rating, weights


def style(stat, jobs, expected, s, step, half_life=180, attack=64., concede=64., league=8., walk=.03, width=28, bins=12, extra=None, past=None, coming=None, soft=1., slope=0., parts=False):
    """Poisson counts with ridges in matches. `walk` is how much the level may move per `width` days.

    expected: log expected goals per job. extra(own, other): more columns made from the centred log goals.
    past/coming: lists of (matches, 2) and (jobs, 2) arrays, more columns per side.
    soft: prior standard deviation of the extra coefficients. slope: the same for league deviations of the two goal coefficients (0 = none).
    """
    m, _, _ = tables()
    d = design()
    y, start, close = interleave(pair(m, f"{stat}_ALL")), m.start.to_numpy(), pair(m, "close")
    make = lambda a, b: np.column_stack([a, b] if extra is None else [a, b, extra(a, b)])
    past, coming = past or [], coming or []
    kd = make(np.zeros(1), np.zeros(1)).shape[1] + len(past)
    base, team = d["level"], sparse.hstack([d["attack"], d["concede"]], format="csr")
    where = np.repeat(d["leagues"].get_indexer(m.league), 2)
    member = sparse.csr_matrix((np.ones(2 * d["n"]), (np.arange(2 * d["n"]), where)), shape=(2 * d["n"], d["L"]))
    ks = 2 * d["L"] if slope else 0
    k0, T = base.shape[1], d["T"]
    out, cut, beta = np.full((len(jobs), 2), np.nan), blocks(jobs.day, step), None
    pieces = {k: out.copy() for k in ("attack", "concede", "odds")}
    for c in np.unique(cut):
        n = np.searchsorted(start, c - RELEASE)
        x = np.where(np.isfinite(close[:n]), close[:n], rated(s, c, np.arange(n))) - MID
        age = np.minimum((c - start[:n]) // (width * DAY), bins)
        drift = np.repeat((age[:, None] <= np.arange(bins)[None]) * 1., 2, axis=0)
        dense = np.column_stack([drift, make(x.ravel(), x[:, ::-1].ravel()), *[np.nan_to_num(v[:n]).ravel() for v in past]])
        own = [member[:2 * n].multiply(v.ravel()[:, None]) for v in (x, x[:, ::-1])] if slope else []
        rows = sparse.hstack([base[:2 * n], sparse.csr_matrix(dense), *own, team[:2 * n]], format="csr")
        level = y[:2 * n].mean()
        if beta is None:
            beta = np.r_[np.full(2, np.log(level)), np.zeros(rows.shape[1] - 2)]
        ridge = np.r_[0., 0., np.full(k0 - 2, league * level), np.full(bins, walk ** -2.), 1., 1., np.full(kd - 2, soft ** -2.), np.full(ks, slope ** -2. if slope else 0.), np.full(T, attack * level), np.full(T, concede * level)]
        beta = newton(rows, y[:2 * n], np.repeat(np.exp2((start[:n] - c) / (half_life * DAY)), 2), ridge, beta)
        k = np.flatnonzero(cut == c)
        i, z = jobs.i.to_numpy()[k], expected[k] - MID
        for v in (0, 1):
            f = make(z[:, v], z[:, 1 - v])
            if coming:
                f = np.column_stack([f, *[np.nan_to_num(e[k, v]) for e in coming]])
            odds = f @ beta[k0 + bins:k0 + bins + kd]
            if slope:
                at = k0 + bins + kd + where[2 * i]
                odds = odds + z[:, v] * beta[at] + z[:, 1 - v] * beta[at + d["L"]]
            at = k0 + bins + kd + ks
            a, b = beta[at:][d["own"][2 * i + v]], beta[at + T:][d["other"][2 * i + v]]
            out[k, v] = np.exp(base[2 * i + v] @ beta[:k0] + beta[k0:k0 + bins].sum() + odds + a + b)
            pieces["odds"][k, v], pieces["attack"][k, v], pieces["concede"][k, v] = odds, a, b
    return (out, beta[k0:k0 + bins + kd + ks], pieces) if parts else (out, beta[k0:k0 + bins + kd + ks])


def forecast(jobs, stat, values) -> pd.DataFrame:
    """The table the bench wants. Jobs without a known team keep 135."""
    f = jobs[["match_key", "day"]].assign(stat=stat, h=values[:, 0], a=values[:, 1])
    b = bench.load("baseline")
    f = b[b.stat == stat][["match_key", "day", "stat", "h", "a"]].merge(f, on=["match_key", "day", "stat"], how="left", suffixes=("_135", ""))
    f["h"], f["a"] = f.h.fillna(f.h_135), f.a.fillna(f.a_135)
    return f[["match_key", "day", "stat", "h", "a"]]

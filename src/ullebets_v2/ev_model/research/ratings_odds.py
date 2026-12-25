"""Style in many match statistics on top of the goal odds (experiments 151 and later). Built from ratings.py (150) and odds_style.py (138).

value = league and venue + effect of the expected goals of both teams + attack and concede style per team, for every statistic at once.
The style is what a team does beyond what its odds say. The count is then explained by the odds and by the style in all statistics.
Expected goals of a past match: its closing odds (goal strength where odds are missing). Of a coming match: 138's guess of the closing odds.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.linalg import cho_factor, cho_solve

from ullebets_v2.ev_model.research import bench, odds_style as od, ratings as R
from ullebets_v2.ev_model.research.core import DAY, RELEASE


class Field:
    """Matches with at least one known team, their cleaned statistics, and the odds explanation at every refit moment."""

    def __init__(self, jobs, step=1, learn_step=7, adjust=True):
        self.m, self.j, _ = od.tables()
        full, y, self.names = R.clean_panel(adjust)
        place = pd.Series(np.arange(len(full)), index=full.match_key)
        self.y = y[place[self.m.match_key].to_numpy()]
        self.d = R.Design(self.m)
        keep = pd.MultiIndex.from_frame(self.j[["match_key", "day"]]).isin(pd.MultiIndex.from_frame(jobs[["match_key", "day"]]))
        self.jobs = self.j[keep].reset_index(drop=True)
        self.step, self.learn_step = step, learn_step
        cut = np.r_[od.blocks(self.jobs.day, step), od.blocks(self.jobs.day, learn_step)]
        self.strength = od.strengths(cut)
        self.expected, _, _ = od.guess(self.jobs, self.strength, step)
        self.close = od.pair(self.m, "close")

    def odds(self, cutoff):
        """Log expected goals (own side) of every match known at the cutoff."""
        n = np.searchsorted(self.d.start, cutoff - RELEASE)
        return np.where(np.isfinite(self.close[:n]), self.close[:n], od.rated(self.strength, cutoff, np.arange(n)))


def fit(d, y, x, cutoff, half_life, games, goal_ridge=1., leave_out=False):
    """x (match, side): log expected goals. Returns attack, defence (team, statistic) beyond the odds, and with leave_out the style of every match without itself."""
    n, L, K = len(x), len(d.leagues), y.shape[2]
    w = np.exp2((d.start[:n] - cutoff) / (half_life * DAY))
    h, a, g, size = d.home[:n], d.away[:n], d.league[:n], len(d.teams)
    ones = np.zeros((n, L))
    ones[np.arange(n), g] = 1
    zero = np.zeros((n, L))
    xh, xa = x - np.average(x, axis=0, weights=w), None
    fh = np.hstack([ones, zero, xh[:, [0]], xh[:, [1]]])
    fa = np.hstack([zero, ones, xh[:, [1]], xh[:, [0]]])
    yh, ya = y[:n, 0], y[:n, 1]
    base = np.stack([w @ yh, w @ ya]) / w.sum()
    rh, ra = yh - base[0], ya - base[1]
    A, B = np.hstack([rh, fh]) * w[:, None], np.hstack([ra, fa]) * w[:, None]

    def gather(index, values):
        out = np.zeros((size, values.shape[1]))
        np.add.at(out, index, values)
        return out
    att, dfn = gather(h, A) + gather(a, B), gather(a, A) + gather(h, B)
    S = np.zeros((size, size))
    np.add.at(S, (h, a), w)
    S = S + S.T
    weight = np.bincount(np.r_[h, a], weights=np.r_[w, w], minlength=size)
    diagonal = np.diag(weight + games)
    if leave_out:
        plus, minus = np.linalg.inv(diagonal + S), np.linalg.inv(diagonal - S)
        p, q = plus @ (att + dfn), minus @ (att - dfn)
    else:
        p, q = (cho_solve(cho_factor(diagonal + sign * S, lower=True, check_finite=False), att + sign * dfn, check_finite=False) for sign in (1, -1))
    solved, cross = np.vstack([(p + q) / 2, (p - q) / 2]), np.vstack([att[:, K:], dfn[:, K:]])
    F = fh.T @ B[:, K:] * 0 + fh.T @ A[:, K:] + fa.T @ B[:, K:]
    F[np.diag_indices_from(F)] += np.r_[np.full(2 * L, R.LEAGUE_GAMES), goal_ridge, goal_ridge]
    fixed = np.linalg.solve(F - cross.T @ solved[:, K:], fh.T @ A[:, :K] + fa.T @ B[:, :K] - cross.T @ solved[:, :K])
    team = solved[:, :K] - solved[:, K:] @ fixed
    out = dict(attack=team[:size], defence=team[size:], weight=weight, goals=fixed[2 * L:], n=n)
    if not leave_out:
        return out
    P, Q = (plus + minus) / 2, (plus - minus) / 2
    hh, ha = P[h, h] + P[a, a] + 2 * Q[h, a], Q[h, h] + Q[a, a] + 2 * P[h, a]
    eh = rh - fh @ fixed - out["attack"][h] - out["defence"][a]
    ea = ra - fa @ fixed - out["attack"][a] - out["defence"][h]
    one, two = 1 - w * hh, w * ha
    det = one ** 2 - two ** 2
    lh, la = (one[:, None] * eh + two[:, None] * ea) / det[:, None], (two[:, None] * eh + one[:, None] * ea) / det[:, None]
    own = np.stack([rh - fh @ fixed - lh, ra - fa @ fixed - la], axis=1)
    count = np.bincount(np.r_[h, a], minlength=size)
    return out, own, np.column_stack([count[h], count[a]]) - 1


def styles(field: Field, half_life, games):
    """(per learning moment: cutoff, job index, odds of the past, style of the past, other games) and the style of every job at its day."""
    d, y, jobs, learn = field.d, field.y, field.jobs, []
    for cutoff, index in R.cutoffs(jobs, field.learn_step):
        x = field.odds(cutoff)
        _, own, seen = fit(d, y, x, cutoff, half_life, games, leave_out=True)
        learn.append((cutoff, index, x, own.astype(np.float32), seen))
    now = np.zeros((len(jobs), 2, y.shape[2]))
    home, away = (d.number[jobs[c]].to_numpy() for c in ("home", "away"))
    for cutoff, i in R.cutoffs(jobs, field.step):
        f = fit(d, y, field.odds(cutoff), cutoff, half_life, games)
        now[i, 0] = f["attack"][home[i]] + f["defence"][away[i]]
        now[i, 1] = f["attack"][away[i]] + f["defence"][home[i]]
    return learn, now


def pairs_of(q):
    """(match, side, signal) -> the same signals of the own side, then of the opponent."""
    return np.concatenate([q, q[:, ::-1]], axis=2)


def penalties(field: Field, stat, columns, ridge, own_ridge=None):
    """One ridge per signal in pairs_of(style[:, :, columns]), with a separate one for the statistic that is forecast."""
    pen = np.full(2 * len(columns), float(ridge))
    if own_ridge is not None:
        k = int(np.flatnonzero(np.asarray(columns) == field.names.index(R.KEY[stat]))[0])
        pen[[k, k + len(columns)]] = own_ridge
    return pen


def explain(field: Field, stat, learn, past, now, penalty, groups=None, belief=4., learn_half_life=365, level_half_life=90, minimum_games=4, goal_ridge=1., trace=None):
    """log count = league level + venue + odds of both teams + signals. Weights learned weekly on all matches known at the moment.

    past: one array (match, side, signal) per learning moment. now: (job, side, signal). penalty: one ridge per signal.
    groups: group number per signal. The ridge of each group is then learned from the same matches (empirical Bayes). It starts at
    `penalty`, which counts as much as `belief` signals. trace: a list that collects (cutoff, ridge per signal).
    """
    m, d, jobs, rows = field.m, field.d, field.jobs, R.Rows(stat, field.jobs)
    P = now.shape[2]
    first = np.asarray(penalty, float)
    pen = np.r_[1e-6, 1e-6, goal_ridge, goal_ridge, first]
    target = m[[f"{x}_{stat}_ALL" for x in "ha"]].to_numpy(float)
    eta, beta = rows.league.copy(), None
    league = np.searchsorted(d.leagues, jobs.league)
    for (cutoff, index, x, _, seen), signal in zip(learn, past):
        n, use = len(x), seen.min(1) >= minimum_games
        w = np.exp2((d.start[:n] - cutoff) / (level_half_life * DAY))
        g, L = d.league[:n], len(d.leagues)
        total = np.bincount(g, weights=w, minlength=L) + R.LEAGUE_GAMES
        centre = np.stack([(np.bincount(g, weights=w * x[:, v], minlength=L) + R.LEAGUE_GAMES * (w @ x[:, v]) / w.sum()) / total for v in (0, 1)], 1)
        dev = lambda z, at: np.stack([z - centre[at], (z - centre[at])[:, ::-1]], 2)  # (match, side, own/opponent)
        X = np.concatenate([dev(x, g)[use], signal[use].astype(float)], 2).reshape(-1, 2 + P)
        scale = X.std(0) + 1e-9
        scale[:2] = 1.
        X = np.column_stack([np.tile([1., 0.], use.sum()), np.tile([0., 1.], use.sum()), X / scale])
        o = R.league_offset(m, d, stat, n, cutoff, level_half_life)[use].reshape(-1)
        weight = np.repeat(np.exp2((d.start[:n][use] - cutoff) / (learn_half_life * DAY)), 2)
        y = target[:n][use].reshape(-1)
        start = beta is None
        beta = R.newton_poisson(X, y, o, pen, weight, beta)
        if groups is not None:
            for _ in range(20 if start else 2):
                pen[4:] = spoken(X, o, beta, weight, pen, bench.spread(stat), np.asarray(groups), first, belief)
                beta = R.newton_poisson(X, y, o, pen, weight, beta)
        if trace is not None:
            trace.append((cutoff, pen[4:].copy()))
        Z = np.concatenate([dev(field.expected[index], league[index]), now[index]], 2) / scale
        eta[index] = rows.league[index] + beta[:2] + Z @ beta[2:]
    return eta, rows, beta


def spoken(X, offset, beta, weight, pen, spread, groups, first, belief):
    """One empirical Bayes step: ridge = spread / variance of the weights in the group, given their size and their uncertainty."""
    H = (X * (weight * np.exp(offset + X @ beta))[:, None]).T @ X
    H[np.diag_indices_from(H)] += pen + 1e-9
    size = beta[4:] ** 2 + spread * np.diag(np.linalg.inv(H))[4:]
    G = groups.max() + 1
    many = np.bincount(groups, minlength=G)
    old = np.bincount(groups, weights=spread / first, minlength=G) / many
    return (spread * (many + belief) / (np.bincount(groups, weights=size, minlength=G) + belief * old))[groups]


def counts(field: Field, stat, learn, now, ridge, columns, own_ridge=None, **settings):
    """The forecast of 151: the style in the chosen statistics is the signal."""
    join = lambda q: pairs_of(q[:, :, columns])
    return explain(field, stat, learn, (join(own) for _, _, _, own, _ in learn), join(now), penalties(field, stat, columns, ridge, own_ridge), **settings)

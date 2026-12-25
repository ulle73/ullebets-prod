"""Opponent-adjusted team ratings for many match statistics at once (experiments 150-155).

For every statistic: value = level of the league at home/away + attack of the team + defence of the opponent, weighted by age, ridge on the ratings.
All statistics share one design matrix, so one factorisation per cutoff serves all of them.
Only matches with start + RELEASE < cutoff are used. Constants (gaps, score state, scales) are learned before the first judged match.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.linalg import cho_factor, cho_solve

from ullebets_v2.ev_model.research import bench, core
from ullebets_v2.ev_model.research.core import DAY, RELEASE

FIXED = bench.stamp(2025, 3, 1)
LEAGUE_GAMES = 8.
REPLACED: dict[str, pd.DataFrame] = {}  # the leak check puts spoiled tables here

ZERO = ["bigChanceCreated", "bigChanceMissed", "bigChanceScored", "hitWoodwork", "offsides", "yellowCards", "redCards", "fouledFinalThird",
        "accurateThroughBall", "goalkeeperSaves", "highClaims", "punches", "diveSaves", "errorsLeadToShot", "errorsLeadToGoal"]  # missing means nobody had any
COUNT = ["cornerKicks", "shotsOnGoal", "totalShotsOnGoal", "shotsOffGoal", "blockedScoringAttempt", "totalShotsInsideBox", "totalShotsOutsideBox",
         "expectedGoals", "finalThirdEntries", "touchesInOppBox", "throwIns", "goalKicks", "freeKicks", "fouls", "totalClearance", "interceptionWon",
         "totalTackle", "ballRecovery", "dispossessed", "passes", "accuratePasses", *ZERO]
WITH_TOTAL = {"accurateCross": "cross", "accurateLongBalls": "long", "finalThirdPhaseStatistic": "final3rd", "dribblesPercentage": "dribble",
              "groundDuelsPercentage": "ground", "aerialDuelsPercentage": "aerial", "wonTacklePercent": "tackle"}
RARE = ("redCards", "hitWoodwork", "punches", "diveSaves", "highClaims", "errorsLeadToGoal", "errorsLeadToShot", "accurateThroughBall", "prevented")
KEY = dict(cornerKicks="cornerKicks", shotsOnGoal="shotsOnGoal", totalShots="totalShotsOnGoal")


def load(name):
    return REPLACED.get(name, None) if name in REPLACED else bench.load(name)


def panel(period="ALL") -> tuple[pd.DataFrame, np.ndarray, list[str]]:
    """Matches in time order and an array (match, side, statistic) on variance-stabilised scales, no missing values."""
    m, s = load("matches"), load("stats")
    s = s[(s.period == period) & s.match_key.isin(m.match_key)]
    wide = {c: s.pivot(index="match_key", columns="key", values=c).reindex(m.match_key) for c in ("home", "away", "home_total", "away_total")}
    raw, there = {}, wide["home"].notna().mean()
    missing = {k for k in [*COUNT, *WITH_TOTAL, "goalsPrevented"] if k not in ZERO and there.get(k, 0) < .8}  # some keys are not split by half
    for name in [k for k in COUNT if k not in missing]:
        pair = [wide[side][name] if name in wide[side] else pd.Series(np.nan, m.match_key) for side in ("home", "away")]
        raw[name] = np.sqrt(np.column_stack([p.fillna(0.) if name in ZERO else p for p in pair]).clip(0))
    for name, short in [(k, v) for k, v in WITH_TOTAL.items() if k not in missing]:
        won, tried = (np.column_stack([wide[f"home{x}"][name], wide[f"away{x}"][name]]) for x in ("", "_total"))
        raw[short + "_won"], raw[short + "_tried"] = np.sqrt(won), np.sqrt(tried)
        raw[short + "_rate"] = (won + 2) / (tried + 4)
    raw["possession"] = np.column_stack([wide["home"]["ballPossession"], wide["away"]["ballPossession"]]) / 10
    raw["duels"] = np.column_stack([wide["home"]["duelWonPercent"], wide["away"]["duelWonPercent"]]) / 10
    raw["pass_rate"] = np.square(raw["accuratePasses"]) / np.square(raw["passes"]).clip(1)
    if "goalsPrevented" not in missing:
        raw["prevented"] = np.column_stack([wide["home"]["goalsPrevented"], wide["away"]["goalsPrevented"]])
    names = list(raw)
    return m, impute(np.stack([raw[n] for n in names], axis=2), m.start.to_numpy()), names


def impute(y, start, until=FIXED, ridge=30.):
    """Fill gaps with a ridge regression on the statistics of the same match that are always there."""
    flat = np.concatenate([np.concatenate([y[:, 0], y[:, 1]], 1), np.concatenate([y[:, 1], y[:, 0]], 1)])  # own, then opponent
    k, early = y.shape[2], np.tile(start < until, 2)
    full = np.isfinite(flat[early]).mean(0) > .999
    x = flat[:, full]
    centre, scale = np.nanmean(x[early], 0), np.nanstd(x[early], 0) + 1e-9
    x = np.nan_to_num((x - centre) / scale)
    out = flat[:, :k].copy()
    for j in np.flatnonzero(~np.isfinite(out).all(0)):
        seen = np.isfinite(out[:, j])
        fit = seen & early
        mean = out[fit, j].mean()
        beta = np.linalg.solve(x[fit].T @ x[fit] + ridge * np.eye(x.shape[1]), x[fit].T @ (out[fit, j] - mean))
        out[~seen, j] = mean + x[~seen] @ beta
    return np.stack([out[:len(y)], out[len(y):]], axis=1)


def goals_by_half(m, first, second, index):
    """Goals per half from the score when it is stored, otherwise shots on goal minus the saves of the other goalkeeper (same in 83 % of matches)."""
    count = lambda y, k: np.square(y[:, :, index[k]])
    derived = [(count(y, "shotsOnGoal") - count(y, "goalkeeperSaves")[:, ::-1]).clip(0) for y in (first, second)]
    e = load("incidents")
    e = e[(e.type == "period") & (e.text == "HT")].drop_duplicates("match_key").set_index("match_key")[["home_score", "away_score"]].reindex(m.match_key).to_numpy(float)
    full = m[["home_score", "away_score"]].to_numpy(float)
    early = np.where(np.isfinite(e).all(1)[:, None], e, derived[0])
    total = np.where(np.isfinite(full).all(1)[:, None], full, derived[0] + derived[1])
    return early, (total - early).clip(0)


def clean_panel(adjust=True):
    """Sum of the two halves for every statistic that is split by half, cleaned from what the score and red cards did to it.

    A team that leads sits back: one goal up at half-time costs .36 standard deviations of possession and .17 of corners after the break.
    The effect per goal is learned on the second half given the half-time score, with both teams' strength removed, before FIXED,
    and is then applied to the average score state of each half (half of the first-half goals, half-time score plus half of the rest).
    """
    m, first, names = panel("1ST")
    second = panel("2ND")[1]
    index = {k: i for i, k in enumerate(names)}
    g1, g2 = goals_by_half(m, first, second, index)
    first, second = (np.concatenate([y, np.sqrt(g)[:, :, None]], 2) for y, g in ((first, g1), (second, g2)))
    names = [*names, "goals"]
    if not adjust:
        return m, first + second, names
    lead = lambda g, most=3.: np.clip(np.stack([g[:, 0] - g[:, 1], g[:, 1] - g[:, 0]], 1), -most, most)
    red = [np.square(y[:, :, index["redCards"]]) for y in (first, second)]
    red = [r - r[:, ::-1] for r in red]
    d = Design(m)
    left = lambda y: (lambda f, own, seen: (y[:f["n"]] - f["level"][d.league[:f["n"]]] - own, seen))(*leave_one_out(d, y, FIXED, 365, 8.))
    cause, seen = left(np.stack([lead(g1), *red], 2))
    ok = seen.min(1) >= 4
    x = cause[ok].reshape(-1, 3)
    late = np.linalg.solve(x.T @ x, x.T @ left(second)[0][ok].reshape(-1, len(names)))
    early = (x[:, 1] @ left(first)[0][ok].reshape(-1, len(names))) / (x[:, 1] @ x[:, 1])
    late[:, index["redCards"]] = early[index["redCards"]] = 0.
    late[0, names.index("goals")] = 0.
    first = first - (.5 * lead(g1))[:, :, None] * late[0] - red[0][:, :, None] * early
    state = np.clip(lead(g1) + .5 * lead(g2), -3, 3)
    second = second - state[:, :, None] * late[0] - red[0][:, :, None] * late[1] - red[1][:, :, None] * late[2]
    return m, first + second, names


class Design:
    """Fast repeated solves for one table of matches."""

    def __init__(self, m: pd.DataFrame):
        self.start = m.start.to_numpy(float)
        assert (np.diff(self.start) >= 0).all()
        self.teams, index = np.unique(np.r_[m.home, m.away], return_inverse=True)
        self.leagues, self.league = np.unique(m.league, return_inverse=True)
        self.home, self.away = index[:len(m)], index[len(m):]
        self.number = pd.Series(np.arange(len(self.teams)), self.teams)

    def fit(self, y, cutoff, half_life, games, league_games=LEAGUE_GAMES, n=None):
        """y (match, side, statistic). Returns dict with level (league, side, statistic), attack and defence (team, statistic), weight (team)."""
        n = np.searchsorted(self.start, cutoff - RELEASE) if n is None else n  # start + RELEASE < cutoff
        w = np.exp2((self.start[:n] - cutoff) / (half_life * DAY))
        h, a, g, size, L, K = self.home[:n], self.away[:n], self.league[:n], len(self.teams), len(self.leagues), y.shape[2]
        used = np.bincount(np.r_[h, a], minlength=size) > 0
        place = np.full(size, -1)
        place[used] = np.arange(used.sum())
        h, a, t = place[h], place[a], int(used.sum())
        yh, ya = y[:n, 0], y[:n, 1]
        base = np.stack([w @ yh, w @ ya]) / w.sum()
        rh, ra = (yh - base[0]) * w[:, None], (ya - base[1]) * w[:, None]
        total = np.bincount(np.r_[h, a], weights=np.r_[w, w], minlength=t)
        S = np.zeros((t, t))
        np.add.at(S, (h, a), w)
        S = S + S.T

        def gather(index, values):
            out = np.zeros((t, values.shape[1]))
            np.add.at(out, index, values)
            return out
        # right hand sides: statistics, then the 2 L league columns (home level, away level)
        one = np.zeros((n, L))
        one[np.arange(n), g] = w
        att = np.hstack([gather(h, rh) + gather(a, ra), gather(h, one), gather(a, one)])  # attack: home row of h, away row of a
        dfn = np.hstack([gather(a, rh) + gather(h, ra), gather(a, one), gather(h, one)])  # defence: a concedes the home row, h the away row
        plus, minus = (cho_factor(np.diag(total + games) + sign * S, lower=True, check_finite=False) for sign in (1, -1))
        p, q = cho_solve(plus, att + dfn, check_finite=False), cho_solve(minus, att - dfn, check_finite=False)
        solved = np.vstack([(p + q) / 2, (p - q) / 2])
        # league levels by the Schur complement
        ln = np.bincount(g, weights=w, minlength=L)
        cross = np.vstack([att[:, K:], dfn[:, K:]])
        lh, la = np.zeros((L, K)), np.zeros((L, K))
        np.add.at(lh, g, rh)
        np.add.at(la, g, ra)
        lev = np.linalg.solve(np.diag(np.r_[ln, ln] + league_games) - cross.T @ solved[:, K:], np.vstack([lh, la]) - cross.T @ solved[:, :K])
        team = solved[:, :K] - solved[:, K:] @ lev
        attack, defence, weight, count = np.zeros((size, K)), np.zeros((size, K)), np.zeros(size), np.zeros(size)
        attack[used], defence[used], weight[used] = team[:t], team[t:], total
        count[used] = np.bincount(np.r_[h, a], minlength=t)
        return dict(level=np.stack([base[0] + lev[:L], base[1] + lev[L:]], axis=1), attack=attack, defence=defence, weight=weight, count=count, n=n)


def leave_one_out(design: Design, y, cutoff, half_life, games, n=None, split=False):
    """Ratings on everything known at the cutoff, and for each of those matches what the ratings without that match say about it.

    Returns the fit, own (match, side, statistic): expected deviation from the league level, and seen (match, side): other games of the team.
    With split also the attack part of own.
    """
    n = np.searchsorted(design.start, cutoff - RELEASE) if n is None else n
    f = design.fit(y, cutoff, half_life, games, n=n)
    h, a, g = design.home[:n], design.away[:n], design.league[:n]
    w = np.exp2((design.start[:n] - cutoff) / (half_life * DAY))
    size = len(design.teams)
    S = np.zeros((size, size))
    np.add.at(S, (h, a), w)
    S = S + S.T
    diagonal = np.diag(f["weight"] + games)
    plus, minus = np.linalg.inv(diagonal + S), np.linalg.inv(diagonal - S)
    P, Q = (plus + minus) / 2, (plus - minus) / 2
    hh = P[h, h] + P[a, a] + 2 * Q[h, a]  # leverage of the home row (attack of h, defence of a); the same for the away row
    ha = Q[h, h] + Q[a, a] + 2 * P[h, a]  # between the two rows
    level = f["level"][g]
    error = y[:n] - level - np.stack([f["attack"][h] + f["defence"][a], f["attack"][a] + f["defence"][h]], axis=1)
    one, two = 1 - w * hh, w * ha
    det = one ** 2 - two ** 2
    left = np.stack([(one[:, None] * error[:, 0] + two[:, None] * error[:, 1]) / det[:, None],
                     (two[:, None] * error[:, 0] + one[:, None] * error[:, 1]) / det[:, None]], axis=1)
    own = y[:n] - level - left
    seen = np.column_stack([f["count"][h], f["count"][a]]) - 1
    if not split:
        return f, own, seen
    ph, pa = P[h, h] + Q[h, a], P[h, a] + Q[h, h]  # attack of h answers to the home row and to the away row
    qa, qh = P[a, a] + Q[a, h], P[h, a] + Q[a, a]  # attack of a answers to the away row and to the home row
    attack = np.stack([f["attack"][h] - (w * ph)[:, None] * left[:, 0] - (w * pa)[:, None] * left[:, 1],
                       f["attack"][a] - (w * qa)[:, None] * left[:, 1] - (w * qh)[:, None] * left[:, 0]], axis=1)
    return f, own, seen, attack


def lookup(design: Design, y, jobs: pd.DataFrame, half_life, games, step=1) -> dict:
    """Ratings for every (match_key, day) in jobs, from results known before the day (step=1) or before the block of days.

    attack, defence: (job, side, statistic) of the side's own team; level: league mean of the side; weight: effective games of the side's team.
    """
    K = y.shape[2]
    out = {k: np.zeros((len(jobs), 2, K)) for k in ("attack", "defence", "level")}
    out["weight"] = np.zeros((len(jobs), 2))
    team = np.column_stack([design.number.reindex(jobs[c]).fillna(-1).astype(int) for c in ("home", "away")])
    league = np.searchsorted(design.leagues, jobs.league)
    for cutoff, i in cutoffs(jobs, step):
        f = design.fit(y, cutoff, half_life, games)
        for side in (0, 1):
            j, known = team[i, side], team[i, side] >= 0
            for k in ("attack", "defence"):
                out[k][i, side] = f[k][j] * known[:, None]
            out["weight"][i, side] = f["weight"][j] * known
            out["level"][i, side] = f["level"][league[i], side]
    return out


def own_deviation(r: dict) -> np.ndarray:
    """Expected deviation from the league level of each side's own statistics, (job, side, statistic). The opponent's is own[:, ::-1]."""
    return r["attack"] + r["defence"][:, ::-1]


def newton_poisson(x, y, offset, ridge, weight=None, start=None, prior=0., steps=30):
    """log mean = offset + x beta, ridge per column towards `prior`. Newton with step halving."""
    w = np.ones(len(y)) if weight is None else weight
    beta = np.zeros(x.shape[1]) if start is None else start.copy()
    prior = np.zeros(x.shape[1]) + prior

    def value(b):
        eta = offset + x @ b
        rate = np.exp(np.minimum(eta, 20))
        return float(w @ (rate - y * eta) + ridge @ (b - prior) ** 2 / 2), rate

    now, rate = value(beta)
    for _ in range(steps):
        gradient = x.T @ (w * (rate - y)) + ridge * (beta - prior)
        H = (x * (w * rate)[:, None]).T @ x
        H[np.diag_indices_from(H)] += ridge + 1e-9
        move = np.linalg.solve(H, gradient)
        size = 1.
        while True:
            after, new_rate = value(beta - size * move)
            if after <= now + 1e-12 or size < 1e-6:
                break
            size /= 2
        beta, gain, now, rate = beta - size * move, now - after, after, new_rate
        if gain < 1e-9 * abs(now) + 1e-10:
            break
    return beta


class Rows:
    """Counts, 135 and league means for one statistic, in the order of `jobs` (job, side)."""

    def __init__(self, stat, jobs, base=None):
        base = bench.load("baseline") if base is None else base
        b = jobs[["match_key", "day"]].merge(base[base.stat == stat], on=["match_key", "day"], how="left", validate="one_to_one")
        table = load("matches").set_index("match_key")
        self.stat, self.jobs = stat, jobs
        self.y = np.column_stack([jobs.match_key.map(table[f"{x}_{stat}_ALL"]) for x in "ha"]).astype(float)
        self.offset = np.log(b[["h", "a"]].to_numpy(float))
        self.league = np.log(b[["h_league", "a_league"]].to_numpy(float))
        self.games = b.games.to_numpy(float)
        self.start, self.day = jobs.start.to_numpy(float), jobs.day.to_numpy(float)
        self.kickoff, self.named = jobs.kickoff.to_numpy(bool), jobs.named.to_numpy(bool)
        self.spread = bench.spread(stat)
        self.judged = self.kickoff & self.named & (self.games >= 5)

    def loss(self, eta):
        """Team log loss per job, as count_report."""
        return core.log_loss(self.y, np.exp(eta), self.spread).mean(1)

    def window(self, name="dev"):
        low, high = bench.DEV if name == "dev" else bench.TEST
        return self.judged & (self.start >= low) & (self.start < high)

    def frame(self, eta):
        return pd.DataFrame(dict(match_key=self.jobs.match_key.to_numpy(), day=self.jobs.day.to_numpy(), stat=self.stat, h=np.exp(eta[:, 0]), a=np.exp(eta[:, 1])))


def cutoffs(jobs, step=7):
    block = (jobs.day // (step * DAY)).to_numpy()
    return [(b * step * DAY, np.flatnonzero(block == b)) for b in np.unique(block)]


def history_rows(design, y, jobs, half_life, games, step=7):
    """For every weekly cutoff the leave-one-out picture of all matches known by then. A list so several statistics can share it."""
    out = []
    for cutoff, index in cutoffs(jobs, step):
        f, own, seen = leave_one_out(design, y, cutoff, half_life, games)
        out.append((cutoff, index, f["n"], own.astype(np.float32), seen))
    return out


def league_offset(m, design, stat, n, cutoff, half_life):
    """Log of the weighted league mean at home and away, for the first n matches."""
    w = np.exp2((design.start[:n] - cutoff) / (half_life * DAY))
    g, L = design.league[:n], len(design.leagues)
    out = np.zeros((n, 2))
    for j, x in enumerate("ha"):
        y = m[f"{x}_{stat}_ALL"].to_numpy(float)[:n]
        base = w @ y / w.sum()
        mean = (np.bincount(g, weights=w * y, minlength=L) + LEAGUE_GAMES * base) / (np.bincount(g, weights=w, minlength=L) + LEAGUE_GAMES)
        out[:, j] = np.log(mean[g])
    return out


def multi(m, design, rows: Rows, past, now, ridge, half_life, prior=0., minimum_games=4, learn_half_life=None, columns=None):
    """Counts straight from all statistics. past: history_rows, now: own deviations at the day of the job (job, side, statistic).

    The weights are learned on every match known at the cutoff (all leagues), each seen from the other matches.
    Returns the log mean per job and side, and per week (cutoff, weights of the standardised signals, scale).
    """
    K = now.shape[2]
    columns = np.arange(2 * K) if columns is None else np.asarray(columns)
    P = len(columns)
    target = m[[f"{x}_{rows.stat}_ALL" for x in "ha"]].to_numpy(float)
    eta, betas, beta = rows.league.copy(), [], None
    pen = np.r_[1e-6, 1e-6, np.broadcast_to(np.asarray(ridge, float), P)]
    join = lambda q: np.concatenate([q, q[:, ::-1]], axis=2)[:, :, columns]  # own statistics, then the opponent's
    for cutoff, index, n, own, seen in past:
        use = seen.min(1) >= minimum_games
        x = join(own[use].astype(float)).reshape(-1, P)
        scale = x.std(0) + 1e-9
        x = np.column_stack([np.tile([1., 0.], use.sum()), np.tile([0., 1.], use.sum()), x / scale])
        o = league_offset(m, design, rows.stat, n, cutoff, half_life)[use].reshape(-1)
        w = None if learn_half_life is None else np.repeat(np.exp2((design.start[:n][use] - cutoff) / (learn_half_life * DAY)), 2)
        pri = np.r_[0., 0., np.broadcast_to(np.asarray(prior, float), P) * scale]
        beta = newton_poisson(x, target[:n][use].reshape(-1), o, pen, w, beta, pri)
        eta[index] = rows.league[index] + beta[:2] + (join(now[index]) / scale) @ beta[2:]
        betas.append((cutoff, beta, scale))
    return eta, betas

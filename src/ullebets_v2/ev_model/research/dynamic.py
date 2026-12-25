"""Team ratings that move over time: a Kalman filter on log counts, many settings side by side.

true_leagues  the real competition and season of every match, worked out from who plays whom
Archive       the arrays the filter needs, matches in time order, batches without a repeated team
run           filters all matches once and forecasts every job from results known before its day

One team has an attack and a defence per statistic. All statistics are filtered together, so shots also inform corners.
A rating is a sum of components. Each has its own prior covariance, memory in days and loss over the summer break.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from ullebets_v2.ev_model.research import bench, core
from ullebets_v2.ev_model.research.core import DAY, RELEASE, STATS

BRAZIL = "brasileirao-serie-a"
# Promoted for the first season in the archive, which has no season before it to compare with.
PROMOTED = {"Ipswich Town", "Leicester City", "Southampton", "Venezia", "Parma", "Como", "Holstein Kiel", "FC St. Pauli", "Saint-Étienne", "Auxerre", "Angers",
            "Criciúma", "Juventude", "Vitória", "Atlético Goianiense"}


def true_leagues(m: pd.DataFrame) -> pd.DataFrame:
    """League and season for every match. A team belongs to the league most of its opponents that season belong to.

    Unlabelled matches are mostly league games against promoted or relegated teams, and four leagues outside the seven.
    League membership is public before the season, so nothing here looks ahead.
    """
    date = pd.to_datetime(m.start, unit="s")
    summer = (date.dt.year - (date.dt.dayofyear < 190)).to_numpy()
    named = m[m.named]
    brazil = set(named.home[named.league == BRAZIL]) | set(named.away[named.league == BRAZIL])
    votes = Counter()
    for h, a in zip(m.home, m.away):
        votes[h] += 1 if a in brazil else -1
        votes[a] += 1 if h in brazil else -1
    brazil |= {t for t, v in votes.items() if v > 0}
    season = {"home": np.where(m.home.isin(brazil), date.dt.year, summer), "away": np.where(m.away.isin(brazil), date.dt.year, summer)}
    h, a = list(zip(m.home, season["home"])), list(zip(m.away, season["away"]))
    rivals, tagged = defaultdict(list), defaultdict(Counter)
    for x, y, league, ok in zip(h, a, m.league, m.named):
        rivals[x].append(y), rivals[y].append(x)
        if ok:
            tagged[x][league] += 1
            tagged[y][league] += 1
    # A team promoted later has a few labelled matches while it still plays most of its games in another league.
    label = {t: c.most_common(1)[0][0] for t, c in tagged.items() if c.most_common(1)[0][1] >= .3 * len(rivals[t])}
    for _ in range(4):
        fresh = {}
        for t in rivals.keys() - label.keys():
            c = Counter(label[r] for r in rivals[t] if r in label)
            if c and c.most_common(1)[0][1] >= max(.5 * len(rivals[t]), 4):
                fresh[t] = c.most_common(1)[0][0]
        label.update(fresh)
    # The rest: connected groups per season, joined over seasons by their teams.
    before = {}
    for s in sorted({t[1] for t in rivals}):
        free, group = {t for t in rivals if t[1] == s and t not in label}, 0
        while free:
            todo, seen = [min(free)], set()
            while todo:
                t = todo.pop()
                if t in seen:
                    continue
                seen.add(t)
                todo += [r for r in rivals[t] if r in free and r not in seen]
            free -= seen
            games = sum(len([r for r in rivals[t] if r in seen]) for t in seen) // 2
            old = Counter(before[t[0]] for t in seen if t[0] in before)
            name = old.most_common(1)[0][0] if old else f"x{s}-{group}" if games >= 50 else "cup"
            group += 1
            label.update({t: name for t in seen})
        before.update({t[0]: v for t, v in label.items() if t[1] == s and v.startswith("x")})
    same = [label[x] if label[x] == label[y] else "cup" for x, y in zip(h, a)]
    # Teams new in a league the archive already covered the season before, plus those known to be promoted in 2024.
    covered = Counter((v, t[1]) for t, v in label.items())
    fresh = {t for t, v in label.items() if v not in ("cup", "a-league-men") and covered[v, t[1] - 1] >= 10 and label.get((t[0], t[1] - 1)) != v}
    names = dict(zip(m.home, m.home_name))
    fresh |= {t for t in label if t[1] == 2024 and names.get(t[0]) in PROMOTED}
    return pd.DataFrame(dict(league=same, season_h=season["home"], season_a=season["away"],
                             new_h=[x in fresh for x in h], new_a=[x in fresh for x in a]), index=m.index)


@dataclass
class Archive:
    stats: tuple = STATS
    counts: pd.DataFrame | None = None  # other measures than the three counts: match_key index, columns h_<name>, a_<name>
    logs: tuple = ()                    # measures whose logarithm has a constant noise, such as expected goals in the odds
    known: pd.DataFrame | None = None   # measures already known on the forecast day: match_key, day, h_<name>, a_<name>
    matches: pd.DataFrame = field(init=False)

    def __post_init__(self):
        m = bench.load("matches").sort_values(["start", "match_key"], ignore_index=True)
        self.matches, true = m, true_leagues(m)
        self.true = true
        self.teams, index = np.unique(np.r_[m.home, m.away], return_inverse=True)
        n = len(m)
        self.home, self.away = index[:n], index[n:]
        self.leagues, self.league = np.unique(true.league, return_inverse=True)
        self.season = np.column_stack([true.season_h, true.season_a]).astype(int)
        self.new = np.column_stack([true.new_h, true.new_a]).astype(bool)
        # Once promoted, always marked: the offset follows the team.
        marked = np.zeros(len(self.teams), bool)
        flag = np.zeros((n, 2), bool)
        for i in range(n):
            for side, t in enumerate((self.home[i], self.away[i])):
                marked[t] |= self.new[i, side]
                flag[i, side] = marked[t]
        self.flag = flag
        columns = []
        for side in "ha":
            for s in self.stats:
                columns.append(m[f"{side}_{s}_ALL"].to_numpy(float) if s in STATS else m.match_key.map(self.counts[f"{side}_{s}"]).to_numpy(float))
        self.y = np.column_stack(columns)
        self.start = m.start.to_numpy(float)
        jobs = bench.load("jobs").merge(m[["match_key"]].reset_index(names="row"), on="match_key").sort_values("day", ignore_index=True)
        self.jobs = jobs
        self.job_row, self.job_day = jobs.row.to_numpy(), jobs.day.to_numpy(float)
        self.log = np.tile([s in self.logs for s in self.stats], 2)
        self.ahead = None
        if self.known is not None:
            before = jobs[["match_key", "day"]].merge(self.known, on=["match_key", "day"], how="left")
            self.ahead = np.column_stack([before[c].to_numpy(float) if (c := f"{side}_{s}") in before else np.full(len(jobs), np.nan) for side in "ha" for s in self.stats])
        self.steps = self._steps()

    def _steps(self):
        """Batches in the order the results become known, with the forecasts in between."""
        steps, done = [], 0
        days, first = np.unique(self.job_day, return_index=True)
        last = np.r_[first[1:], len(self.job_day)]
        def add(upto):
            nonlocal done
            rows = np.arange(done, upto)
            done = max(done, upto)
            for day in np.unique(self.start[rows] // DAY):
                rest = rows[self.start[rows] // DAY == day]
                while len(rest):
                    used, now, later = set(), [], []
                    for i in rest:
                        pair = {self.home[i], self.away[i]}
                        if pair & used:
                            later.append(i)
                        else:
                            now.append(i)
                        used |= pair
                    steps.append(("learn", np.array(now), None))
                    rest = np.array(later, int)
        for day, i, j in zip(days, first, last):
            add(np.searchsorted(self.start, day - RELEASE))
            steps.append(("forecast", np.arange(i, j), day))
        add(len(self.start))
        return steps


@dataclass
class Component:
    """One part of the rating. All arrays start with the settings axis M. D = 2 x statistics (attacks, then defences)."""
    prior: np.ndarray            # M, D, D
    memory: np.ndarray           # M, D  days until a deviation has shrunk to 37 percent
    keep: np.ndarray             # M, D  share of a deviation that survives a season break
    home_only: bool = False      # added at home, subtracted away


def run(a: Archive, parts: list[Component], noise, base, level_days, level_games, world_days, world_games, promoted=None, moved=None, cup_noise=1., clip=None,
        jobs=True, stop=None, inspect=None, ahead_noise=0.):
    """Returns the mean before each match (M, matches, D) and, with jobs, for each job (M, jobs, D). D: home counts, then away counts.

    noise: D x D covariance of (count - mean) / sqrt(mean). level_*: memory and prior of the league level, world_*: of the common level.
    ahead_noise: extra variance of what is known on the forecast day, one number or one per job.
    promoted: M x D rating offset for teams new in their league. moved: M x D share of the old rating kept when the league changes.
    """
    S, D, C = len(a.stats), 2 * len(a.stats), len(parts)
    M = parts[0].prior.shape[0]
    T, L, N = len(a.teams), len(a.leagues), len(a.start)
    swap = np.r_[S:D, 0:S]
    x = np.zeros((M, T, C, D))
    P = np.zeros((M, T, C, D, C, D))
    prior = np.zeros((M, C, D, C, D))
    for c, part in enumerate(parts):
        prior[:, c, :, c, :] = part.prior
    P[:] = prior[:, None]
    memory = np.stack([p.memory for p in parts], 1)  # M, C, D
    keep = np.stack([p.keep for p in parts], 1)
    home_only = np.array([p.home_only for p in parts])
    signs = (np.ones(C), np.where(home_only, -1., 1.))
    seen, year, marked = np.full(T, np.nan), np.full(T, 9999), np.zeros(T, bool)
    noise = np.broadcast_to(noise, (M, D, D))
    column = lambda v: np.broadcast_to(np.asarray(v, float), (M,))[:, None]
    level_days, level_games, world_days, world_games = map(column, (level_days, level_games, world_days, world_games))
    A, E = np.zeros((M, L, D)), np.zeros((M, L, D))
    AW, EW, told = np.zeros((M, D)), np.zeros((M, D)), a.start[0]
    promoted = np.zeros((M, D)) if promoted is None else np.broadcast_to(promoted, (M, D))
    moved = np.ones((M, D)) if moved is None else np.broadcast_to(moved, (M, D))
    before = np.full((M, N, D), np.nan)
    out = np.full((M, len(a.job_row), D), np.nan) if jobs else None
    where = np.arange(D)

    def levels(now):
        f, g = np.exp2(-(now - told) / (level_days * DAY))[:, :, None], np.exp2(-(now - told) / (world_days * DAY))
        few, some = level_games[:, :, None] * base, world_games * base
        size = E * f + few
        return (A * f + few) / size, (AW * g + some) / (EW * g + some), size

    def carry(team, now, season, flag):
        """Factor on the deviation from the time since the last match and any season break."""
        gap = np.nan_to_num(now - seen[team], nan=0.).clip(min=0) / DAY
        f = np.exp(-gap[None, :, None, None] / memory[:, None])
        broke = season > year[team]
        f = np.where(broke[None, :, None, None], f * keep[:, None], f)
        shifted = flag & ~marked[team]
        return np.where(shifted[None, :, None, None], f * moved[:, None, None], f)

    def ratings(r, now):
        """Both teams on the day: state, covariance and the sum of the two on the scale of the log mean."""
        states = []
        for side, team in enumerate((a.home[r], a.away[r])):
            f = carry(team, now, a.season[r, side], a.flag[r, side])
            v = f.reshape(M, len(r), C * D)
            both = v[..., :, None] * v[..., None, :]
            states.append((x[:, team] * f, both * P[:, team].reshape(M, len(r), C * D, C * D) + (1 - both) * prior.reshape(M, 1, C * D, C * D)))
        eta = states[0][0].sum(2) + a.flag[r, 0][:, None] * promoted[:, None]
        return states, eta + ((states[1][0] * signs[1][:, None]).sum(2) + a.flag[r, 1][:, None] * promoted[:, None])[..., swap]

    def surprise(r, states, mean, size, ok):
        """Covariance of the log error of a match, and of that error with each team's state."""
        K, lg = len(r), a.league[r]
        root = np.where(a.log, 1., 1 / np.sqrt(mean))
        V = root[..., :, None] * noise[:, None] * root[..., None, :]
        V = V * np.where((a.leagues[lg] == "cup")[None, :], column(cup_noise), 1.)[..., None, None]
        V[..., where, where] += noise[:, None, where, where] / size[:, lg] * np.where(a.log, base, 1.)
        V[..., where, where] += np.where(ok, 0., 1e6)
        gains = []
        for side, (_, p) in enumerate(states):
            sign = signs[side]
            pb = (p.reshape(M, K, C * D, C, D) * sign[:, None]).sum(3)  # P B'
            bpb = (pb.reshape(M, K, C, D, D) * sign[:, None, None]).sum(2)
            if side:
                pb, bpb = pb[..., swap], bpb[..., swap, :][..., swap]
            V += bpb
            gains.append(pb)
        return V, gains

    for kind, rows, day in a.steps:
        if kind == "forecast":
            if not jobs:
                continue
            r = a.job_row[rows]
            states, eta = ratings(r, day)
            lev, world, size = levels(day)
            mean = base * lev[:, a.league[r]] * world[:, None] * np.exp(eta)
            if a.ahead is not None and np.isfinite(a.ahead[rows]).any():
                # What is already known about the match moves the rest through the joint covariance.
                seen_now = np.isfinite(a.ahead[rows])
                V, _ = surprise(r, states, mean, size, True)
                error = np.where(seen_now, np.log(np.where(seen_now, a.ahead[rows], 1.) / mean), 0.)
                S_known = V + np.where(seen_now, 0., 1e6)[..., :, None] * np.eye(D)
                S_known[..., where, where] += ahead_noise if np.ndim(ahead_noise) == 0 else np.asarray(ahead_noise)[rows][None, :, None]
                cross = V * seen_now[:, None, :]
                mean = mean * np.exp((cross @ np.linalg.solve(S_known, error[..., None]))[..., 0])
            out[:, rows] = mean
            continue
        if stop is not None and a.start[rows[0]] >= stop:
            break
        h, w, lg, now = a.home[rows], a.away[rows], a.league[rows], a.start[rows].max()
        K = len(rows)
        states, eta = ratings(rows, a.start[rows])
        lev, world, size = levels(now)
        team_part = np.exp(eta)
        mean = base * lev[:, lg] * world[:, None] * team_part
        before[:, rows] = mean
        y = a.y[rows]
        ok = np.isfinite(y)
        error = np.where(ok, np.where(a.log, np.log(np.where(ok, y, 1.) / mean), (y - mean) / mean), 0.)
        if clip is not None:
            error = np.clip(error, -clip, clip)
        V, gains = surprise(rows, states, mean, size, ok)
        W = np.linalg.inv(V)
        for side, (team, (mx, p), pb) in enumerate(zip((h, w), states, gains)):
            G = pb @ W
            x[:, team] = mx + (G @ error[..., None])[..., 0].reshape(M, K, C, D)
            P[:, team] = (p - G @ np.swapaxes(pb, -1, -2)).reshape(M, K, C, D, C, D)
            seen[team], year[team] = a.start[rows], a.season[rows, side]
            marked[team] |= a.flag[rows, side]
        # Levels: discounted sums of actual counts and of what the ratings alone expect.
        hot = np.zeros((K, L))
        hot[np.arange(K), lg] = 1
        f, g = np.exp2(-(now - told) / (level_days * DAY))[:, :, None], np.exp2(-(now - told) / (world_days * DAY))
        filled = np.broadcast_to(np.where(ok, y, mean), mean.shape)
        A = A * f + np.einsum("mkd,kl->mld", filled, hot)
        E = E * f + np.einsum("mkd,kl->mld", base * world[:, None] * team_part, hot)
        AW = AW * g + filled.sum(1)
        EW = EW * g + (base * lev[:, lg] * team_part).sum(1)
        told = now
        if inspect is not None:
            inspect(rows, mean, error, V, x, P)
    return before, out, dict(x=x, P=P, seen=seen, lev=levels(a.start[-1] if stop is None else stop)[0])


def forecasts(a: Archive, out, setting=0) -> pd.DataFrame:
    """One setting as match_key, day, stat, h, a for the three count statistics."""
    S = len(a.stats)
    parts = [a.jobs[["match_key", "day"]].assign(stat=s, h=out[setting][:, a.stats.index(s)], a=out[setting][:, S + a.stats.index(s)]) for s in STATS]
    return pd.concat(parts, ignore_index=True)


# Chosen on DEV in 144. Days, shares of variance and log rates.
SETTING = dict(sd=.9, slow_days=3000., keep=.9, fast_share=.15, fast_days=20., home_share=.02, home_days=2000., home_keep=.9, promoted_attack=-.1, promoted_defence=.08, moved=.2,
               level_days=365., level_games=250., world_days=45., world_games=40., cup_noise=2.)


def filter_all(a: Archive, prior, noise, base, setting=None, **options):
    """`run` for one setting: a slow rating, a short-lived form and a small home effect with the same correlations."""
    c = {**SETTING, **(setting or {})}
    D = len(prior)
    full = lambda v: np.full((1, D), float(v))
    own = prior[None] * c["sd"] ** 2
    parts = [Component(own * (1 - c["fast_share"]), full(c["slow_days"]), full(c["keep"])), Component(own * c["fast_share"], full(c["fast_days"]), full(0)),
             Component(own * c["home_share"], full(c["home_days"]), full(c["home_keep"]), home_only=True)]
    promoted = np.repeat([c["promoted_attack"], c["promoted_defence"]], D // 2)[None]
    return run(a, parts, noise, base, c["level_days"], c["level_games"], c["world_days"], c["world_games"], promoted=promoted, moved=full(c["moved"]), cup_noise=c["cup_noise"], **options)


def _positive(c):
    w, v = np.linalg.eigh((c + c.T) / 2)
    return (v * np.maximum(w, 1e-6)) @ v.T


def learn_covariance(a: Archive, stop: float, setting=None, rounds=16, begin=bench.stamp(2024, 10, 1), minimum=12):
    """EM on matches before `stop`: covariance of the ratings between teams, and of the noise inside a match."""
    c = {**SETTING, **(setting or {}), "sd": 1.}
    S, D = len(a.stats), 2 * len(a.stats)
    base = np.nanmean(a.y[a.start < bench.stamp(2024, 12, 2)], 0)
    shape = np.full((D, D), -.32)
    shape[:S, :S] = shape[S:, S:] = .7
    shape[np.arange(S), S + np.arange(S)] = shape[S + np.arange(S), np.arange(S)] = -.45
    np.fill_diagonal(shape, 1)
    prior, noise = shape * .17 ** 2, np.diag(np.full(D, 1.4))
    enough = np.bincount(np.r_[a.home, a.away][np.tile(a.start < stop, 2)], minlength=len(a.teams)) >= minimum
    for _ in range(rounds):
        total, expected, count = np.zeros((D, D)), np.zeros((D, D)), 0

        def collect(rows, mean, error, V, x, P):
            nonlocal total, expected, count
            pick = (a.start[rows] >= begin) & np.isfinite(a.y[rows]).all(1)
            if pick.any():
                root = np.where(a.log, 1., np.sqrt(mean[0][pick]))
                r = error[0][pick] * root
                total += r.T @ r
                expected += np.einsum("kij,ki,kj->ij", V[0][pick], root, root) - noise * pick.sum()
                count += pick.sum()

        _, _, end = filter_all(a, prior, noise, base, c, jobs=False, stop=stop, inspect=collect)
        noise = _positive((total - expected) / count)
        x, P = end["x"][0][enough][:, 0], end["P"][0][enough][:, 0, :, 0]
        prior = _positive((x.T @ x / len(x) + P.mean(0)) / (1 - c["fast_share"]))
    return prior, noise, base


@dataclass
class Model:
    """Everything `run` needs, with one covariance per component. Learned by `learn_model`, used by `filter_model`."""
    base: np.ndarray
    noise: np.ndarray
    parts: dict                  # name -> dict(cov=D x D, days, keep, home_only)
    promoted: np.ndarray         # D
    moved: float = .2
    level: tuple = (365., 250.)
    world: tuple = (45., 40.)
    cup_noise: float = 2.
    ahead_noise: float = 0.


def filter_model(a: Archive, m: Model, **options):
    D = len(m.base)
    parts = [Component(p["cov"][None], np.broadcast_to(p["days"], (1, D)).astype(float), np.broadcast_to(p["keep"], (1, D)).astype(float), p.get("home_only", False)) for p in m.parts.values()]
    return run(a, parts, m.noise, m.base, *m.level, *m.world, promoted=m.promoted[None], moved=np.full((1, D), m.moved), cup_noise=m.cup_noise, ahead_noise=m.ahead_noise, **options)


def start_model(a: Archive, parts: dict, promoted_attack=-.1, promoted_defence=.08, spread=.17, **options) -> Model:
    """A plain first guess. parts: name -> dict(share, days, keep, home_only)."""
    S, D = len(a.stats), 2 * len(a.stats)
    early = a.start < bench.stamp(2024, 12, 2)
    with np.errstate(invalid="ignore"):
        base = np.array([np.nanmean(v[early]) if np.isfinite(v[early]).sum() >= 100 else np.nanmean(v[np.isfinite(v)][:300]) for v in a.y.T])
    shape = np.full((D, D), -.32)
    shape[:S, :S] = shape[S:, S:] = .7
    shape[np.arange(S), S + np.arange(S)] = shape[S + np.arange(S), np.arange(S)] = -.45
    np.fill_diagonal(shape, 1)
    made = {k: dict(cov=shape * spread ** 2 * p["share"], **{q: v for q, v in p.items() if q != "share"}) for k, p in parts.items()}
    return Model(base, np.diag(np.where(a.log, .0025, 1.4)), made, np.repeat([promoted_attack, promoted_defence], S).astype(float), **options)


def learn_model(a: Archive, m: Model, stop: float, rounds=16, begin=bench.stamp(2024, 10, 1), minimum=12, learn=("slow", "fast"), log_noise=None, teams=None) -> Model:
    """EM on matches before `stop`: one covariance per component in `learn` and the noise of the counts.

    Slow parts are read from the last state of every team, fast ones from the state after every match with all measures present.
    log_noise fixes the variance of the logarithmic measures, without any link to the noise of the counts.
    """
    D = len(m.base)
    m = Model(**{**m.__dict__, "parts": {k: dict(v) for k, v in m.parts.items()}})
    enough = np.bincount(np.r_[a.home, a.away][np.tile(a.start < stop, 2)], minlength=len(a.teams)) >= minimum
    if teams is not None:
        enough &= teams
    names = list(m.parts)
    quick = [k for k in names if np.max(m.parts[k]["days"]) < 200]
    for _ in range(rounds):
        total, expected, count = np.zeros((D, D)), np.zeros((D, D)), 0
        moments, used = {k: np.zeros((D, D)) for k in quick}, 0

        def collect(rows, mean, error, V, x, P):
            nonlocal total, expected, count, used
            pick = (a.start[rows] >= begin) & np.isfinite(a.y[rows]).all(1)
            if pick.any():
                root = np.where(a.log, 1., np.sqrt(mean[0][pick]))
                r = error[0][pick] * root
                total += r.T @ r
                expected += np.einsum("kij,ki,kj->ij", V[0][pick], root, root) - m.noise * pick.sum()
                count += pick.sum()
                for team in (a.home[rows][pick], a.away[rows][pick]):
                    for k in quick:
                        c = names.index(k)
                        moments[k] += x[0, team, c].T @ x[0, team, c] + P[0, team][:, c, :, c].sum(0)
                    used += len(team)

        _, _, end = filter_model(a, m, jobs=False, stop=stop, inspect=collect)
        noise = _positive((total - expected) / count)
        if log_noise is not None and a.log.any():
            noise[a.log] = 0
            noise[:, a.log] = 0
            noise[np.diag_indices(D)] = np.where(a.log, log_noise, np.diag(noise))
        m.noise = noise
        for k in learn:
            c = names.index(k)
            if k in quick:
                m.parts[k]["cov"] = _positive(moments[k] / used)
            else:
                x, P = end["x"][0][enough][:, c], end["P"][0][enough][:, c, :, c]
                m.parts[k]["cov"] = _positive(x.T @ x / len(x) + P.mean(0))
    return m


def goal_odds(name="odds"):
    """Expected goals in the odds: the last known price of past matches, and what was known on every forecast day."""
    g = bench.load("goals").merge(bench.load("matches")[["match_key", "start"]], on="match_key")
    g = g[(g.kind != "kambi") | (g.observed <= g.start)]
    g = g.assign(rank=g.kind.map(dict(ref_close=0, kambi=1, ref_open=2))).sort_values(["match_key", "rank", "observed"], ascending=[True, True, False]).drop_duplicates("match_key")
    past = g.set_index("match_key")[["gh", "ga"]].set_axis([f"h_{name}", f"a_{name}"], axis=1)
    ahead = bench.load("goals_jobs")[["match_key", "day", "gh", "ga"]].set_axis(["match_key", "day", f"h_{name}", f"a_{name}"], axis=1)
    return past, ahead

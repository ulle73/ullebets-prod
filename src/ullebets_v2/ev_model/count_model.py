"""134. League-aware team counts with settings chosen before any price exists."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import betainc, expit, gammainc, gammaln, logit

from ullebets_v2.ev_model.team_strength import DAY, STATS, _optimize

RELEASE = 3 * 3600
LEAGUE_GAMES = 8
CLIP = 1e-6


def add_league(counts: pd.DataFrame) -> pd.DataFrame:
    """Name unlabelled fixtures by what is known about the two teams."""
    known = counts.dropna(subset=["league"])
    teams = set(known.home) | set(known.away)
    cup = counts.home.isin(teams) | counts.away.isin(teams)
    return counts.assign(league=counts.league.fillna(pd.Series(np.where(cup, "cup", "other"), counts.index)))


def fit(history: pd.DataFrame, cutoff: float, half_life: float, games: float) -> dict:
    """Weighted Poisson rates for one statistic from results released before the cutoff."""
    if history.empty or (history.start + RELEASE).max() >= cutoff or history.stat.nunique() != 1:
        raise ValueError("Expected earlier counts for a single statistic")
    teams, index = np.unique(np.r_[history.home, history.away], return_inverse=True)
    leagues, league = np.unique(history.league, return_inverse=True)
    n, size, m = len(teams), len(leagues), len(history)
    venue = np.repeat([0, 1], m)
    local = 2 + np.tile(league, 2) + venue * size
    attack = 2 + 2 * size + index
    defence = 2 + 2 * size + n + np.roll(index, m)
    y = np.r_[history.h, history.a].astype(float)
    weight = np.tile(np.exp2((history.start.to_numpy() - cutoff) / (half_life * DAY)), 2)
    base = np.bincount(venue, weights=y * weight) / np.bincount(venue, weights=weight)
    ridge = np.r_[0., 0., np.full(2 * size, LEAGUE_GAMES * base.mean()), np.full(2 * n, games * base.mean())]

    def loss(beta):
        eta = beta[venue] + beta[local] + beta[attack] + beta[defence]
        rate = np.exp(eta)
        error = weight * (rate - y)
        gradient = sum(np.bincount(k, weights=error, minlength=len(beta)) for k in (venue, local, attack, defence))
        return float(weight @ (rate - y * eta) + ridge @ beta ** 2 / 2), gradient + ridge * beta

    beta = _optimize(loss, np.r_[np.log(base.clip(min=CLIP)), np.zeros(2 * size + 2 * n)])
    ratings = beta[2 + 2 * size:]
    return dict(base=beta[:2], league=pd.DataFrame(beta[2:2 + 2 * size].reshape(2, size).T, index=leagues),
                teams=pd.DataFrame(dict(attack=ratings[:n], defence=ratings[n:], games=np.bincount(index)), index=teams))


def forecast(model: dict, fixtures: pd.DataFrame) -> pd.DataFrame:
    """League mean (log) and team deviation for both sides. Unknown teams get the league mean."""
    home, away = (model["teams"].reindex(fixtures[k]).fillna(0).to_numpy() for k in ("home", "away"))
    local = model["league"].reindex(fixtures.league).fillna(0).to_numpy()
    return pd.DataFrame(dict(h_base=model["base"][0] + local[:, 0], a_base=model["base"][1] + local[:, 1],
                             h_dev=home[:, 0] + away[:, 1], a_dev=away[:, 0] + home[:, 1],
                             games=np.minimum(home[:, 2], away[:, 2])), index=fixtures.index)


def replay(counts: pd.DataFrame, fixtures: pd.DataFrame, step: int, half_life: float, games: float) -> pd.DataFrame:
    """Refit once per block of days, on results released before the block."""
    result = []
    for block, batch in fixtures.groupby(fixtures.start // (step * DAY)):
        cutoff = block * step * DAY
        result.append(forecast(fit(counts[counts.start + RELEASE < cutoff], cutoff, half_life, games), batch)
                      .assign(latest=counts.start[counts.start + RELEASE < cutoff].max(), cutoff=cutoff))
    return pd.concat(result).loc[fixtures.index]


def log_loss(y, mean, spread):
    """Negative binomial with variance spread times mean. Poisson at one."""
    if spread <= 1 + 1e-6:
        return mean - y * np.log(mean) + gammaln(y + 1)
    size = mean / (spread - 1)
    return -(gammaln(y + size) - gammaln(size) - gammaln(y + 1) - size * np.log(spread) + y * np.log1p(-1 / spread))


def fit_spread(y, mean) -> float:
    return float(minimize_scalar(lambda s: log_loss(y, mean, s).mean(), bounds=(1, 6), method="bounded").x)


def over(line, mean, spread):
    """P(count > line)."""
    k = np.floor(line) + 1
    if spread <= 1 + 1e-6:
        return gammainc(k, mean)
    return betainc(k, mean / (spread - 1), 1 - 1 / spread)


def implied_mean(line, probability, spread):
    """Mean count that gives the quoted probability of over."""
    low, high = np.full(len(line), 1e-3), np.full(len(line), 200.)
    for _ in range(60):
        middle = (low + high) / 2
        above = over(line, middle, spread) > probability
        high, low = np.where(above, middle, high), np.where(above, low, middle)
    return (low + high) / 2


def deviations(forecasts, side):
    return np.column_stack([forecasts[s][f"{side}_dev"] for s in STATS])


def blend_means(forecasts, stat, beta):
    f = forecasts[stat]
    return [np.exp(f[f"{side}_base"].to_numpy() + beta[0] + deviations(forecasts, side) @ beta[1:]) for side in "ha"]


def by_scope(rows, h, a):
    return np.select([rows.scope == "home", rows.scope == "away"], [h, a], default=h + a)


def near_even(prices: pd.DataFrame, first: bool = False) -> pd.DataFrame:
    """One near-even half line per match, statistic and scope from the first or last capture."""
    p = prices[(prices.period == "ALL") & prices.ladder_ok & (prices.line % 1 == .5) & (prices.line > 0) & prices.over.gt(1)
               & (prices.observed <= prices.start - 300)]
    p = p[(p.stat != "cornerKicks") | p.under.gt(1)].copy()
    p["price"] = np.where(p.stat == "cornerKicks", (1 / p.over) / (1 / p.over + 1 / p.under), 1 / p.over)
    group = p.groupby(["match_key", "stat", "scope"])["observed"]
    p = p[p["observed"] == group.transform("min" if first else "max")]
    p = p.assign(gap=(p.price - .5).abs()).sort_values(["match_key", "stat", "scope", "gap", "line"])
    return p.drop_duplicates(["match_key", "stat", "scope"]).reset_index(drop=True)


def fit_blend(y, base, deviations, own):
    """Let deviations in all statistics explain one count, shrunk towards only its own."""
    x = np.column_stack([np.ones(len(y)), deviations])
    prior = np.r_[0., np.eye(len(STATS))[own]]

    def loss(beta):
        eta = base + x @ beta
        rate = np.exp(eta)
        return float((rate - y * eta).sum() + 25 * ((beta - prior) ** 2).sum()), x.T @ (rate - y) + 50 * (beta - prior)

    return _optimize(loss, prior)


def fit_weight(price, model, y, weight, use_model):
    """Logistic correction of the price with a nonnegative weight on the model."""
    offset, x = logit(price), np.column_stack([np.ones(len(y)), logit(model) - logit(price)])

    def loss(beta):
        eta = offset + x @ beta
        return float(weight @ (np.logaddexp(0, eta) - y * eta) + beta @ beta / 2), x.T @ (weight * (expit(eta) - y)) + beta

    return _optimize(loss, np.zeros(2), [(None, None), (0, None if use_model else 0)])


def walk_forward(rows: pd.DataFrame, minimum: int = 100) -> pd.DataFrame:
    """Daily refits for one statistic, using only results released before the day."""
    day = rows.observed // DAY * DAY
    out = rows.assign(day=day, control=np.nan, blend=np.nan, weight=np.nan)
    for today, batch in out.groupby("day"):
        train = out[(out.start + RELEASE < today) & (out.day < today)]
        if train.match_key.nunique() < minimum:
            continue
        share = 1 / train.groupby("match_key").line.transform("size").to_numpy()
        for name in ("control", "blend"):
            a, w = fit_weight(train.price.to_numpy(), train.model.to_numpy(), train.y.to_numpy(), share, name == "blend")
            out.loc[batch.index, name] = expit(logit(batch.price) + a + w * (logit(batch.model) - logit(batch.price)))
        out.loc[batch.index, "weight"] = w
    return out.dropna(subset=["blend"])


def level(past: pd.DataFrame, now: float, half_life: float = 30, matches: float = 20) -> float:
    """135. Recent actual over forecast count, shrunk towards no change."""
    past = past[past.start + RELEASE < now]
    if past.empty:
        return 1.
    weight = np.exp2((past.start - now) / (half_life * DAY))
    prior = matches * past.forecast.mean()
    return float(((weight * past.actual).sum() + prior) / ((weight * past.forecast).sum() + prior))


def fit_count_weight(market, model, y, scope, share, use_model):
    """Poisson correction of the price-implied mean. One intercept per scope, one nonnegative weight."""
    offset = np.log(market)
    x = np.column_stack([*(scope == name for name in ("all", "away", "home")), np.log(model) - offset]).astype(float)

    def loss(beta):
        eta = offset + x @ beta
        rate = np.exp(eta)
        return float(share @ (rate - y * eta) + beta @ beta / 2), x.T @ (share * (rate - y)) + beta

    return _optimize(loss, np.zeros(4), [(None, None)] * 3 + [(0, None if use_model else 0)])


def learn_counts(train: pd.DataFrame) -> dict:
    """One set of coefficients with the model and one, the control, without it."""
    share = 1 / (train.groupby("match_key").line.transform("size") * train.spread).to_numpy()
    return {name: fit_count_weight(train.market_mean.to_numpy(), train["mean"].to_numpy(), train.actual.to_numpy(float),
                                   train.scope.to_numpy(), share, name == "blend") for name in ("control", "blend")}


def correct(rows: pd.DataFrame, beta) -> pd.DataFrame:
    """Corrected mean count and its probability of over at the quoted line."""
    beta = np.asarray(beta)
    shift = beta[:3][np.searchsorted(["all", "away", "home"], rows.scope)]
    mean = np.exp(np.log(rows.market_mean) + shift + beta[3] * np.log(rows["mean"] / rows.market_mean))
    probability = pd.Series(np.nan, rows.index)
    for spread, part in rows.groupby("spread"):
        probability[part.index] = over(part.line.to_numpy(), mean[part.index].to_numpy(), spread).clip(CLIP, 1 - CLIP)
    return pd.DataFrame(dict(mean=mean, probability=probability))


def walk_forward_counts(rows: pd.DataFrame, minimum: int = 100) -> pd.DataFrame:
    """As walk_forward, but learned from the size of the count."""
    out = rows.assign(day=rows.observed // DAY * DAY, control=np.nan, blend=np.nan, weight=np.nan,
                      control_mean=np.nan, blend_mean=np.nan)
    for today, batch in out.groupby("day"):
        train = out[(out.start + RELEASE < today) & (out.day < today)]
        if train.match_key.nunique() < minimum:
            continue
        for name, beta in learn_counts(train).items():
            out.loc[batch.index, [name + "_mean", name]] = correct(batch, beta).to_numpy()
        out.loc[batch.index, "weight"] = beta[3]
    return out.dropna(subset=["blend"])

"""Freeze the numbers of ev_model/style_model.py, and check on old matches that the forecast is worth building on. No prices of ours are used.

    python scripts/research/freeze_style_model.py <folder with long_model.py and e376_history.py> <its data folder>          only the check
    ... --write                                                                                                               and style_model.json
Both folders belong to the research of tests 376 to 382, which is kept outside this repository's main branch.

The check, decided on 29 December 2026 before it was run. Seasons 2021 to 2026, every season with weights learned on the seasons before:
  the forecast's log loss on shots on target of both teams against the goal odds and the level alone, one value per match.
  Passed when it is better in both leagues, and by at least two standard errors in the two together. Otherwise there is no model.
"""
from dataclasses import replace
import json
from math import sqrt
from pathlib import Path
import sys

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "src"), sys.argv[1]]
import e376_history as history  # noqa: E402

history.PLACE = Path(sys.argv[2])
import long_model as lm  # noqa: E402
from ullebets_v2.ev_model import style_model as sm  # noqa: E402
from ullebets_v2.ev_model.research import bench, core  # noqa: E402

LEAGUES = {"SC0": "scottish-premiership", "P1": "primeira-liga"}


def main() -> None:
    t = lm.matches()
    parts, plain = [], None
    kept = np.load(history.PLACE / "features.npz")
    for i, stat in enumerate(sm.STATS):
        if stat != sm.STAT:
            parts.append(kept["X"][:, :, 4 * i:4 * i + 4])
            continue
        b = lm.bases(t, stat)  # without the other leagues' common movement, which the model cannot follow with two files
        for m in sm.MEMORY:
            _, level, r = lm.run(t, stat, b, replace(lm.LEVEL[stat], world=0., team=m, prior=sm.PRIOR))
            parts.append(np.stack([np.log(r[:, [0, 1]]), np.log(r[:, [3, 2]])], 2))
        plain = b * level[:, None]
    X, y, k = np.concatenate(parts, 2), t[[f"h_{sm.STAT}", f"a_{sm.STAT}"]].to_numpy(float), bench.spread(sm.STAT)
    Z = np.concatenate([np.ones((*X.shape[:2], 1)), X], 2)

    def weights(before: int) -> np.ndarray:
        a = (t.season < before).to_numpy()
        return lm.weigh(plain[a].ravel(), Z[a].reshape(-1, Z.shape[2]), y[a].ravel(), k)[1:]

    f = np.full(plain.shape, np.nan)
    for s in range(2010, sm.SEASON + 1):
        b = (t.season == s).to_numpy()
        f[b] = plain[b] * np.exp(X[b] @ weights(s))
    gain, late = lm.losses(t, sm.STAT, f) - lm.losses(t, sm.STAT, plain), t.season.ge(2021).to_numpy()
    say = lambda d: f"{len(d)} matches, {1e4 * d.mean():+.1f} ten-thousandths, z {d.mean() / d.std(ddof=1) * sqrt(len(d)):+.1f}"  # noqa: E731
    chosen = {c: gain[late & t.league.eq(c).to_numpy()] for c in LEAGUES}
    both = np.concatenate(list(chosen.values()))
    passed = all(d.mean() < 0 for d in chosen.values()) and both.mean() / both.std(ddof=1) * sqrt(len(both)) <= -2
    for c, d in {**chosen, "together": both}.items():
        print(c, say(d))
    print("PASSED" if passed else "FAILED")

    known = t.league.isin(LEAGUES).to_numpy() & t.season.between(2016, sm.SEASON - 1).to_numpy()
    spread = dict(team=core.fit_spread(y[known].ravel(), f[known].ravel()), total=core.fit_spread(y[known].sum(1), f[known].sum(1)))
    learned = dict(shape={s: lm.shape(t, s, sm.SEASON).tolist() for s in sm.STATS}, weights=weights(sm.SEASON).tolist(), spread=spread,
                   mean={s: float(np.nanmean(t[[f"h_{s}", f"a_{s}"]].to_numpy(float))) for s in sm.STATS}, start={})
    print("spread", {a: round(b, 3) for a, b in spread.items()}, "weights", np.round(learned["weights"], 3).tolist())

    # The engine that runs every day has to say what the research said
    for code, name in LEAGUES.items():
        mine = t[t.league == code].copy()
        mine["at"] = np.flatnonzero(t.league.eq(code))
        state, apart = sm.blank(), []
        for (season, _), day in mine.groupby(["season", "day"], sort=True):
            if season == sm.SEASON and name not in learned["start"]:
                teams = {x for side in ("home", "away") for x in mine[mine.season >= season - 1][side]}
                learned["start"][name] = json.loads(json.dumps(state))
                for s in learned["start"][name]["stats"].values():
                    for what in ("attack", "defence"):
                        s[what] = {a: [round(v, 5) for v in b] for a, b in sorted(s[what].items()) if a in teams}
            rows = [dict(season=int(r.season), home=r.home, away=r.away, goals=(r.gh, r.ga), counts={s: (getattr(r, f"h_{s}"), getattr(r, f"a_{s}")) for s in sm.STATS}) for r in day.itertuples()]
            if season == sm.SEASON:
                for r, at in zip(rows, day["at"]):
                    said = sm.forecast(sm._summer(state, r["season"]), r["home"], r["away"], r["goals"], learned)
                    apart.append(max(abs(said["home"] / f[at, 0] - 1), abs(said["away"] / f[at, 1] - 1)))
            sm.play(state, rows, learned)
        print(name, len(apart), "matches this season, largest difference from the research", f"{100 * max(apart):.2f} percent")
    if "--write" in sys.argv and passed:
        path = Path(sm.__file__).with_name("style_model.json")
        path.write_text(json.dumps(learned, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
        print("wrote", path.name, path.stat().st_size, "bytes")


if __name__ == "__main__":
    main()

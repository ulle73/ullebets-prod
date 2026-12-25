"""The proofs from 290 and 293 on new matches only, since 26 December 2026. Both may be read every day.

290: one crown bet against Unibet's first price on the result of every match. 293: one crown bet on the price moving towards the forecast,
without what the first price and the league mean say by themselves (corrected in 323 before the first match).

    run.sh scripts/research/forward_proof.py                 candidate 218
    RESEARCH_DATA=data/v2/research_live_257 run.sh scripts/research/forward_proof.py 257
"""
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import sys

os.environ.setdefault("RESEARCH_DATA", "data/v2/research_live")  # before the bench is imported
sys.path.insert(0, str(Path(__file__).parent))

import numpy as np
import pandas as pd

import e290_daily_proof as e290
import e293_daily_move as e293
import e318_stop_alarm as e318
import e323_proof_without_pull as e323
from ullebets_v2.ev_model.research import bench, core, mended, mix, price_blend as pb

BEGIN = bench.stamp(2026, 12, 26)


def forecast(name):
    return mix.mix(["138", "146", "151"]) if name == "218" else pd.read_parquet(bench.DATA / "forecasts/257_candidate.parquet")


def main(name="218", begin=BEGIN):
    r = pb.prices("first")
    f = forecast(name)
    coming = set(bench.load("matches").query("source == 'coming'").match_key)
    gap = np.log(pb.by_scope(r, f) / r.fair.to_numpy())
    model = pb.model(r, {name: f})["mean"].to_numpy()
    controls = {"priset": pb.model(r, {}), "priset med vår nivå": pb.model(r, {"nivå": np.exp(pb.level_gap(r, gap)) * r.fair.to_numpy()})}
    bad = mended.strange(r[r.start >= begin].reset_index(drop=True), f)  # a price that belongs to another market proves nothing (325)
    sane = lambda d: np.array([k not in bad for k in zip(d.match_key, d.stat)], bool)
    new = ((r.start >= begin) & ~r.match_key.isin(coming)).to_numpy() & sane(r)
    out = dict(at=datetime.now(UTC).isoformat(timespec="minutes"), model=name, begin=begin, matches=int(r[new & r.stat.isin(e290.SHOTS).to_numpy()].match_key.nunique()))
    print(f"{name}: {out['matches']} nya matcher med pris på skott eller skott på mål")
    if out["matches"]:
        for label, control in controls.items():
            w, _ = e290.factors(r[new], model[new], control["mean"].to_numpy()[new])
            path = np.exp(np.log(e290.careful(w)).cumsum())
            out[label] = dict(amount=float(path.iloc[-1]), highest=float(path.max()))
            print(f"   en krona mot {label} är nu {path.iloc[-1]:.2f}, högst hittills {path.max():.2f} (bevisat vid 20, väntat i mitten efter cirka 350 matcher)")
    r = e323.rows({name: f})
    s, start = e323.clean(r[~r.match_key.isin(coming) & sane(r)].reset_index(drop=True), name)
    s = s[start.reindex(s.index) >= begin]
    print(f"   prisets rörelse: {len(s)} nya matcher med två avläsningar")
    if len(s):
        path = e293.amount(s.to_numpy())
        missing = e318.deficit(s, e318.USUAL)
        out["rörelse"] = dict(matches=len(s), amount=float(path[-1]), highest=float(path.max()), towards=float(s.gt(0).mean()), alarm=float(missing[-1]))
        print(f"   en krona på att priset rör sig mot {name} är nu {path[-1]:.2f}, högst hittills {path.max():.2f}, mot oss i {s.gt(0).mean():.0%} (bevisat vid 20, väntat i mitten efter cirka 40 matcher, under 1 efter 60 = något är fel)")
        rung = s.index[missing > e318.LIMIT]
        print(f"   stopplarmet står på {missing[-1]:.1f} av {e318.LIMIT} (över gränsen = sluta spela och leta fel, 318)" + (f". LARM {pd.to_datetime(start[rung[0]], unit='s'):%Y-%m-%d}" if len(rung) else ""))
    if begin == BEGIN:
        with open(bench.DATA / "proof.jsonl", "a", encoding="utf-8") as file:
            file.write(json.dumps(out, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "218", bench.stamp(*map(int, sys.argv[2].split("-"))) if len(sys.argv) > 2 else BEGIN)

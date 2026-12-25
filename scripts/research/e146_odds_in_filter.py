"""146. Goal odds as a measurement inside the moving ratings: the closing odds of every past match, and today's odds before the forecast.

--dev   covariances from matches before 15 July 2025 (judged on the autumn) and before TEST
--leak  every result and closing price from 2025-10-01 replaced: forecasts before that day must not change
--test  one look at TEST and both price reports
"""
import sys

import numpy as np

from ullebets_v2.ev_model.research import bench, dynamic, stack
from ullebets_v2.ev_model.research.core import STATS

PARTS = dict(slow=dict(share=.85, days=3000., keep=.95), fast=dict(share=.15, days=20., keep=0.), home=dict(share=.01, days=2000., keep=.9, home_only=True))


def archive():
    past, ahead = dynamic.goal_odds()
    return dynamic.Archive(stats=(*STATS, "odds"), counts=past, logs=("odds",), known=ahead)


def learned(a, stop, rounds=24):
    return dynamic.learn_model(a, dynamic.start_model(a, PARTS, moved=.4), stop, rounds=rounds, log_noise=.006)


if __name__ == "__main__":
    a = archive()
    if "--dev" in sys.argv:
        for name, stop in (("kovarians före 15 juli", bench.stamp(2025, 7, 15)), ("kovarians före TEST", bench.TEST[0])):
            m = learned(a, stop)
            f = dynamic.forecasts(a, dynamic.filter_model(a, m)[1])
            bench.count_report(f, 146, name)
            if stop < bench.TEST[0]:  # the autumn alone, not used for the covariances
                whole, bench.DEV = bench.DEV, (stop, bench.DEV[1])
                bench.count_report(f, 146, name + ", bara hösten")
                bench.DEV = whole
        for k in ("slow", "fast"):
            c = m.parts[k]["cov"]
            s = np.sqrt(np.diag(c))
            print(k, "spridning", s.round(3), "samband med målodds", (c / np.outer(s, s))[3].round(2))
    if "--leak" in sys.argv:
        m = learned(a, bench.stamp(2025, 7, 15), rounds=4)
        before = dynamic.filter_model(a, m)[1][0]
        cut = bench.stamp(2025, 10, 1)
        a.y[a.start >= cut] = np.where(a.log, 9., 60.)
        after = dynamic.filter_model(a, m)[1][0]
        early = a.job_day <= cut
        print("största ändring före", np.abs(after - before)[early].max(), "efter", np.abs(after - before)[~early].max(), "prognoser", early.sum(), (~early).sum())
    if "--test" in sys.argv:
        f = dynamic.forecasts(a, dynamic.filter_model(a, learned(a, bench.TEST[0]))[1])
        stack.save(f, 146, "odds_in_filter")
        bench.count_report(f, 146, "målodds i filtret", window="test", leagues=True)
        for which in ("last", "first"):
            bench.price_report(f, 146, "målodds i filtret", which=which)

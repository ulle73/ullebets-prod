import pandas as pd

from ullebets_v2.ev_model.archive_integrity import PERIODS, STATS, from_sources


def data(keys):
    return pd.DataFrame([
        dict(match_key=k, start=1, home="1", away="2", available=15000, stat=stat, period=p,
             h=home * (2 if p == "ALL" else 1), a=away * (2 if p == "ALL" else 1))
        for k in keys for stat, home, away in zip(STATS, (2, 1, 3), (3, 2, 4))
        for p in PERIODS
    ])


def copy_of(key, source="local"):
    return dict(match_key=key, start=1, home="1", away="2", source=source,
                items=[[r.stat, r.period, str(r.h), str(r.a), r.h, r.a]
                       for r in data([key]).itertuples()])


def test_detect_inconsistent_duplicate_and_require_cross_copy_support():
    bad = copy_of("a")
    bad["items"].append(["totalShots", "ALL", "6", "8", 10, 4])
    archive = data(["a", "b"])
    rows, audit = from_sources(archive, [bad, copy_of("b")])
    assert set(rows.match_key) == {"b"}
    assert audit.status.tolist() == ["uncorroborated", "verified"]
    archive.loc[(archive.match_key == "a") & (archive.stat == "totalShots"), "h"] = 99
    rows, audit = from_sources(archive, [bad, copy_of("a"), copy_of("b")])
    assert audit.changed.tolist() == [True, False]
    assert rows[rows.stat == "totalShots"].h.eq(6).all()
    assert archive.h.max() == 99
    periods, _ = from_sources(archive, [bad, copy_of("a"), copy_of("b")], all_periods=True)
    assert len(periods) == 18
    assert periods[(periods.stat == "totalShots") & (periods.period == "1ST")].h.eq(3).all()


def test_reject_different_kickoff_display_half_sum_or_mongo_revision():
    raw = data("abcdef")
    copies = [copy_of(k) for k in "abcde"]
    copies[0]["start"] = 2
    copies[1]["items"][0][2] = "15"
    copies.append(copy_of("b"))
    copies[2]["items"][0][2:6] = ["8", "6", 8, 6]
    copies[3]["source"] = "mongo"
    raw.loc[raw.match_key == "d", "h"] = 1
    rows, audit = from_sources(raw, copies)
    assert set(rows.match_key) == {"e"}
    assert audit.status.tolist() == ["identity", "display_disagreement", "count_contradiction",
                                    "different_mongo_archive", "verified", "missing"]


def test_copy_agreement_is_order_independent():
    raw = data(["a", "b"])
    x, y = copy_of("a"), copy_of("a")
    y["items"][3][4] = 100
    a, _ = from_sources(raw, [x, y, copy_of("b")])
    b, _ = from_sources(raw, [copy_of("b"), y, x])
    pd.testing.assert_frame_equal(a, b)

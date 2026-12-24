from datetime import UTC, datetime, timedelta

from ullebets_v2.ev_model import training_archive as archive
from ullebets_v2.ev_model.archive_integrity import PERIODS
from ullebets_v2.ev_model.team_strength import STATS

START = datetime(2026, 3, 1, 15, tzinfo=UTC)
KEY = "sofascore:1"


def counts(first=2):
    return {(s, p): (first * (2 if p == "ALL" else 1),) * 2 for s in STATS for p in PERIODS}


def match(**changes):
    return {"home": "10", "away": "20", "start": START.timestamp(), "saved": 1.0, "counts": counts(), **changes}


def price(line=8.5, side="over", odds=1.9, minutes=60, source="app", event="5"):
    return (KEY, event, "cornerKicks", "ALL", "all", line, side, odds, START.timestamp() - minutes * 60, source)


def frame(*rows):
    return archive.price_frame(list(rows), {KEY: match()})


def raw(first=2, **changes):
    blocks = [{"period": p, "groups": [{"statisticsItems": [
        {"key": s, "home": str(v[0]), "away": str(v[1]), "homeValue": v[0], "awayValue": v[1]}
        for (s, q), v in counts(first).items() if q == p]}]} for p in PERIODS]
    return {"matchId": 1, "homeTeamId": 10, "awayTeamId": 20, "timestamp": int(START.timestamp()),
            "savedAt": "2026-03-02T00:00:00+00:00", "matchDetails": {"statistics": blocks}, **changes}


def test_repeated_team_files_become_one_match_and_disagreement_is_removed():
    matches, audit = archive.legacy_matches([raw(), raw()])
    assert list(matches) == [KEY] and audit == {"verified": 1}
    assert archive.legacy_matches([raw(), raw(first=3)]) == ({}, {"ambiguous": 1})
    assert archive.legacy_matches([raw(), raw(timestamp=5)]) == ({}, {"identity": 1})


def test_sources_are_merged_only_when_they_agree():
    merged, conflicts = archive.combine_matches({KEY: match()}, {KEY: match(saved=9.0)})
    assert (merged[KEY]["source"], merged[KEY]["saved"], conflicts) == ("both", 1.0, {})
    assert archive.combine_matches({KEY: match()}, {KEY: match(counts=counts(3))}) == ({}, {"counts": 1})


def test_prices_at_or_after_kickoff_never_enter():
    prices, audit = frame(price(minutes=10), price(minutes=0), price(minutes=-5))
    assert len(prices) == 1 and audit["at_or_after_kickoff"] == 2
    assert prices.last_price.tolist() == [True] and prices.actual.tolist() == [8]


def test_duplicates_collapse_and_conflicting_odds_are_removed():
    prices, audit = frame(price(), price(), price(line=9.5, odds=2.1), price(line=9.5, odds=2.2))
    assert prices.line.tolist() == [8.5]
    assert (audit["repeated"], audit["conflicting_odds"]) == (2, 1)


def test_impossible_ladder_flags_the_whole_capture_but_not_others():
    prices, _ = frame(price(8.5, odds=1.9), price(9.5, odds=1.5), price(8.5, minutes=20))
    assert prices.set_index(["observed", "line"]).ladder_ok.tolist() == [False, False, True]
    prices, _ = frame(price(8.5, "under", 1.9), price(9.5, "under", 2.4))
    assert not prices.ladder_ok.any()


def test_legacy_reader_drops_relabelled_snapshots_and_unknown_conditions():
    line = {"statKey": "cornerKicks", "period": "ALL", "scope": "total", "line": 8.5, "odds": 1.9, "condition": "över"}
    at = START - timedelta(hours=2)
    rows, audit = archive.legacy_prices([{"matchId": 1, "eventId": 5, "snapshots": [
        {"type": "forward", "fetchedAt": at, "lines": [line, {**line, "condition": "?"}]},
        {"type": "backtest", "fetchedAt": at, "lines": [line]}]}])
    assert rows == [(KEY, "5", "cornerKicks", "ALL", "all", 8.5, "over", 1.9, at.timestamp(), "app")]
    assert audit == {"unknown_market": 1, "other_snapshot_type": 1}

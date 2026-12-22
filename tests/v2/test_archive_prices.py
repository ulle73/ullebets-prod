from datetime import datetime, UTC, timedelta

import duckdb
import pandas as pd
import pytest

from ullebets_v2.ev_model.archive_prices import recover


START = datetime(2025, 12, 22, 19, tzinfo=UTC)
META = dict(match_id="7", event_id="e", league_name="Bundesliga",
            home_team_name="A", away_team_name="B")


def price(minutes, odds=1.9, **kwargs):
    stamp = (START - timedelta(minutes=minutes)).replace(tzinfo=None)
    row = dict(META, snapshot_fetched_at=stamp.isoformat(), odds_decimal=odds,
               stat_key="totalShots", period="ALL", scope="home", direction="over",
               snapshot_type="forward" if minutes > 15 else "closing", line_value=12.5)
    return {**row, **kwargs}


def sample(rows, **changes):
    line = dict(META, home_team_id="1", away_team_id="2", kickoff_ts=START.timestamp(),
                stat_key="cornerKicks", period="ALL", has_latest_prematch_snapshot=True,
                has_authoritative_teamstats_outcome=True, is_primary_target=True,
                match_mapping_method="exact_match_id")
    with duckdb.connect() as db:
        db.execute("SET TimeZone='Europe/Stockholm'")
        db.register("lines", pd.DataFrame([{**line, **changes}]))
        db.register("snapshots", pd.DataFrame(rows))
        db.register("archive", pd.DataFrame([dict(match_key="sofascore:7", start=START.timestamp(),
                                                  home="1", away="2")]))
        return recover(db)


def test_archive_utc_window_exact_identity_and_duplicate_conflicts():
    result, audit = sample([price(120), price(120, 2.), price(90), price(90), price(60),
                            price(30, snapshot_type="backtest"), price(15, snapshot_type="forward"),
                            price(10, 1.6, scope="away"), price(10, 1.55, line_value=13.5),
                            price(12, 1.7), price(8, 1.8), price(4, 1.5)])
    assert audit["repeats"] == 2 and audit["rejected"] == 1
    [row] = result.to_dict("records")
    assert row["observed"] == START.timestamp() - 90 * 60
    assert row["closing_time"] == START.timestamp() - 12 * 60
    assert row["closing_odds"] == 1.7 and row["missing_block"]


@pytest.mark.parametrize("changes", [dict(away_team_id="1"), dict(kickoff_ts=0), dict(home_team_name="X")])
def test_reject_wrong_fixture(changes):
    assert sample([price(60)], **changes)[0].empty


def test_reject_multiple_events_and_keep_unpaired_prices():
    assert sample([price(60), price(30, event_id="second")])[0].empty
    result, _ = sample([price(60), price(3)], stat_key="totalShots")
    assert len(result) == 1 and result.closing_time.isna().all() and not result.missing_block.any()

from scripts.forward_v2.build_teamprofiles import _log_summary, parse_args


def test_daily_profile_covers_the_last_enriched_day(monkeypatch) -> None:
    monkeypatch.setattr("sys.argv", ["build_teamprofiles.py", "--through-date", "2026-12-31"])
    assert parse_args().profile_date == "2027-01-01"
    monkeypatch.setattr("sys.argv", ["build_teamprofiles.py", "--profile-date", "2026-12-31"])
    assert parse_args().profile_date == "2026-12-31"


def test_teamprofile_cli_does_not_emit_full_profile_documents() -> None:
    summary = {
        "job": "build_teamprofiles",
        "teamprofiles": 2,
        "profile_docs": [{"statistics": {"very": "large"}}],
    }

    assert _log_summary(summary) == {
        "job": "build_teamprofiles",
        "teamprofiles": 2,
    }

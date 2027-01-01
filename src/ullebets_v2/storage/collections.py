from __future__ import annotations

from typing import Any

JOB_RUNS = "job_runs"
PARITY_REPORTS = "parity_reports"
AUDIT_REPORTS = "audit_reports"
HEALTH_REPORTS = "health_reports"

SUPPORT_SOURCES = "support_sources"
SUPPORT_LEAGUES = "support_leagues"
SUPPORT_TEAMS = "support_teams"
SUPPORT_RANKINGS = "support_rankings"
LEAGUE_TABLES = "league_tables"

RAW_FIXTURES = "raw_fixtures"
FIXTURES_CANONICAL = "fixtures_canonical"
FIXTURE_SOURCE_LINKS = "fixture_source_links"

RAW_MATCH_STATISTICS = "raw_match_statistics"
RAW_INCIDENTS = "raw_incidents"
RAW_SHOTMAPS = "raw_shotmaps"
RAW_RESULTS = "raw_results"
RAW_LINEUPS = "raw_lineups"
RAW_MATCH_DETAILS = "raw_match_details"
RAW_PLAYER_STATS = "raw_player_stats"
MATCH_REFEREES = "match_referees"
MATCH_RESULTS_CANONICAL = "match_results_canonical"
MATCH_STATS_CANONICAL = "match_stats_canonical"

TEAMPROFILES = "teamprofiles"
MATCHUPS_SCORE = "matchups_score"
MATCHUPS_LEAGUE_AVG = "matchups_league_avg"
MATCHUP_OBSERVATIONS = "matchup_observations"
MATCHUP_RESULTS = "matchup_results"
MARKET_BIAS_OBSERVATIONS = "market_bias_observations"
MARKET_BIAS_PROFILES = "market_bias_profiles"

RAW_ODDS_KAMBI = "raw_odds_kambi"
UNIBET_EVENT_LINKS = "unibet_event_links"
MARKET_OFFERS = "market_offers"
MARKET_SNAPSHOTS = "market_snapshots"
LINEUP_PRICES = "lineup_prices"
RAW_OTHER_BOOKS = "raw_other_books"
OTHER_BOOK_LINKS = "other_book_links"
OTHER_BOOK_PRICES = "other_book_prices"
OTHER_BOOK_TIPS = "other_book_tips"
BET365_TIPS = "bet365_tips"
BET365_RESULTS = "bet365_results"
BOOK_COMPARISONS = "book_comparisons"
DISAGREEMENT_TIPS = "disagreement_tips"
DISAGREEMENT_RESULTS = "disagreement_results"
PINNACLE_TIPS = "pinnacle_tips"
PINNACLE_RESULTS = "pinnacle_results"
BEST_PRICE_TIPS = "best_price_tips"
BEST_PRICE_RESULTS = "best_price_results"
CONDITIONS_TIPS = "conditions_tips"
CONDITIONS_RESULTS = "conditions_results"
MATCH_CONDITIONS = "match_conditions"
LOCK_TIPS = "lock_tips"
GOAL_WATCH = "goal_watch"
STANDING_TIPS = "standing_line_tips"
STANDING_RESULTS = "standing_line_results"
GOAL_TIPS = "goal_tips"
GOAL_RESULTS = "goal_results"
ASIAN_CORNER_TIPS = "asian_corner_tips"
ASIAN_CORNER_RESULTS = "asian_corner_results"
FRESH_GOAL_TIPS = "fresh_goal_tips"
FRESH_GOAL_RESULTS = "fresh_goal_results"
FRESH_CORNER_TIPS = "fresh_corner_tips"
FRESH_CORNER_RESULTS = "fresh_corner_results"
TEAM_CORNER_TIPS = "team_corner_tips"
TEAM_CORNER_RESULTS = "team_corner_results"
CORNER_HALF_TIPS = "corner_half_tips"
CORNER_HALF_RESULTS = "corner_half_results"
TEAM_SHOT_TIPS = "team_shot_tips"
TEAM_SHOT_RESULTS = "team_shot_results"
TEAM_TARGET_TIPS = "team_target_tips"
TEAM_TARGET_RESULTS = "team_target_results"
DAILY_TIPS = "daily_list_tips"
DAILY_RESULTS = "daily_list_results"
BACKTEST_LINES = "backtest_lines"  # can be made again from the stored answers
TIPSTER_TIPS = "tipster_copy_tips"
TIPSTER_RESULTS = "tipster_copy_results"
ADAPTIVE_CORNER_TIPS = "adaptive_corner_tips"
ADAPTIVE_CORNER_RESULTS = "adaptive_corner_results"
ADAPTIVE_CORNER_LESSONS = "adaptive_corner_lessons"
CORNER_LINE_TIPS = "corner_line_tips"
CORNER_LINE_RESULTS = "corner_line_results"
LOCK_FINDS = "lock_finds"
LOCK_RESULTS = "lock_results"
LINEUP_TIPS = "lineup_tips"
LINEUP_RESULTS = "lineup_results"
CORNER_MATCHES = "corner_matches"
CORNER_PRICES = "corner_prices"
CORNER_SNAPSHOTS = "corner_snapshots"
CORNER_COUNTS = "corner_counts"
STYLE_MATCHES = "style_matches"
STYLE_SNAPSHOTS = "style_snapshots"
STYLE_COUNTS = "style_counts"
STYLE_TIPS = "style_tips"
STYLE_RESULTS = "style_results"
MODEL_SNAPSHOTS = "model_snapshots"
EV_MODEL_SCORES = "ev_model_scores"
ADAPTIVE_EV_MODELS = "adaptive_ev_models"
COUNT_MODELS = "count_models"
COUNT_PROOFS = "count_proofs"
COUNT_TIPS = "count_tips"
COUNT_RESULTS = "count_results"
FORMULA_OBSERVATIONS = "formula_observations"
FORMULA_RESULTS = "formula_results"
FORMULA_PERFORMANCE = "formula_performance"

SETTLED_BETS = "settled_bets"
CLOSING_LINES = "closing_lines"
CLOSING_WATCH_SESSIONS = "closing_watch_sessions"
CLV_TRACKING = "clv_tracking"
FORWARD_BETS = "forward_bets"
FORWARD_RESULTS = "forward_results"
PREDICTION_EXPORTS = "prediction_exports"

ANALYSIS_RUNS = "analysis_runs"
ANALYSIS_SNAPSHOTS = "analysis_snapshots"
ANALYSIS_CANDIDATES = "analysis_candidates"
TRAINING_EXPORTS = "training_exports"

CANONICAL_COLLECTION_NAMES = (
    JOB_RUNS,
    PARITY_REPORTS,
    AUDIT_REPORTS,
    HEALTH_REPORTS,
    SUPPORT_SOURCES,
    SUPPORT_LEAGUES,
    SUPPORT_TEAMS,
    SUPPORT_RANKINGS,
    LEAGUE_TABLES,
    RAW_FIXTURES,
    FIXTURES_CANONICAL,
    FIXTURE_SOURCE_LINKS,
    RAW_MATCH_STATISTICS,
    RAW_INCIDENTS,
    RAW_SHOTMAPS,
    RAW_RESULTS,
    RAW_LINEUPS,
    RAW_MATCH_DETAILS,
    RAW_PLAYER_STATS,
    MATCH_REFEREES,
    MATCH_RESULTS_CANONICAL,
    MATCH_STATS_CANONICAL,
    TEAMPROFILES,
    MATCHUPS_SCORE,
    MATCHUPS_LEAGUE_AVG,
    MATCHUP_OBSERVATIONS,
    MATCHUP_RESULTS,
    MARKET_BIAS_OBSERVATIONS,
    MARKET_BIAS_PROFILES,
    RAW_ODDS_KAMBI,
    UNIBET_EVENT_LINKS,
    MARKET_OFFERS,
    MARKET_SNAPSHOTS,
    LINEUP_PRICES,
    RAW_OTHER_BOOKS,
    OTHER_BOOK_LINKS,
    OTHER_BOOK_PRICES,
    OTHER_BOOK_TIPS,
    BET365_TIPS,
    BET365_RESULTS,
    BOOK_COMPARISONS,
    DISAGREEMENT_TIPS,
    DISAGREEMENT_RESULTS,
    PINNACLE_TIPS,
    PINNACLE_RESULTS,
    BEST_PRICE_TIPS,
    BEST_PRICE_RESULTS,
    CONDITIONS_TIPS,
    CONDITIONS_RESULTS,
    MATCH_CONDITIONS,
    LOCK_TIPS,
    GOAL_WATCH,
    STANDING_TIPS,
    STANDING_RESULTS,
    GOAL_TIPS,
    GOAL_RESULTS,
    ASIAN_CORNER_TIPS,
    ASIAN_CORNER_RESULTS,
    FRESH_GOAL_TIPS,
    FRESH_GOAL_RESULTS,
    FRESH_CORNER_TIPS,
    FRESH_CORNER_RESULTS,
    TEAM_CORNER_TIPS,
    TEAM_CORNER_RESULTS,
    CORNER_HALF_TIPS,
    CORNER_HALF_RESULTS,
    TEAM_SHOT_TIPS,
    TEAM_SHOT_RESULTS,
    TEAM_TARGET_TIPS,
    TEAM_TARGET_RESULTS,
    DAILY_TIPS,
    DAILY_RESULTS,
    BACKTEST_LINES,
    TIPSTER_TIPS,
    TIPSTER_RESULTS,
    ADAPTIVE_CORNER_TIPS,
    ADAPTIVE_CORNER_RESULTS,
    ADAPTIVE_CORNER_LESSONS,
    CORNER_LINE_TIPS,
    CORNER_LINE_RESULTS,
    LOCK_FINDS,
    LOCK_RESULTS,
    LINEUP_TIPS,
    LINEUP_RESULTS,
    CORNER_MATCHES,
    CORNER_PRICES,
    CORNER_SNAPSHOTS,
    CORNER_COUNTS,
    STYLE_MATCHES,
    STYLE_SNAPSHOTS,
    STYLE_COUNTS,
    STYLE_TIPS,
    STYLE_RESULTS,
    MODEL_SNAPSHOTS,
    EV_MODEL_SCORES,
    ADAPTIVE_EV_MODELS,
    COUNT_MODELS,
    COUNT_PROOFS,
    COUNT_TIPS,
    COUNT_RESULTS,
    FORMULA_OBSERVATIONS,
    FORMULA_RESULTS,
    FORMULA_PERFORMANCE,
    SETTLED_BETS,
    CLOSING_LINES,
    CLOSING_WATCH_SESSIONS,
    CLV_TRACKING,
    FORWARD_BETS,
    FORWARD_RESULTS,
    PREDICTION_EXPORTS,
    ANALYSIS_RUNS,
    ANALYSIS_SNAPSHOTS,
    ANALYSIS_CANDIDATES,
    TRAINING_EXPORTS,
)

# Legacy bootstrap names kept only for cleanup/migration of the initial mixed layout.
LEGACY_SUFFIX_COLLECTION_RENAMES = {
    "teamprofiles_v2": TEAMPROFILES,
    "matchups_score_v2": MATCHUPS_SCORE,
    "matchups_league_avg_v2": MATCHUPS_LEAGUE_AVG,
    "settled_bets_v2": SETTLED_BETS,
    "closing_lines_v2": CLOSING_LINES,
    "clv_tracking_v2": CLV_TRACKING,
    "forward_bets_v2": FORWARD_BETS,
    "prediction_exports_v2": PREDICTION_EXPORTS,
    "analysis_runs_v2": ANALYSIS_RUNS,
    "analysis_snapshots_v2": ANALYSIS_SNAPSHOTS,
    "analysis_candidates_v2": ANALYSIS_CANDIDATES,
    "training_exports_v2": TRAINING_EXPORTS,
}

LEGACY_SUFFIX_COLLECTION_NAMES = tuple(LEGACY_SUFFIX_COLLECTION_RENAMES)


def list_known_collection_names(database: Any) -> set[str]:
    if hasattr(database, "list_collection_names"):
        return set(database.list_collection_names())
    if isinstance(database, dict):
        return set(database.keys())
    raise TypeError("Database object must expose list_collection_names() or behave like a mapping.")


def inspect_collection_name_contract(database: Any) -> dict[str, object]:
    visible_names = list_known_collection_names(database)
    legacy_suffix_collections = sorted(name for name in visible_names if name in LEGACY_SUFFIX_COLLECTION_RENAMES)
    canonical_collections = sorted(name for name in visible_names if name in CANONICAL_COLLECTION_NAMES)
    unexpected_collections = sorted(
        name
        for name in visible_names
        if name not in CANONICAL_COLLECTION_NAMES
        and name not in LEGACY_SUFFIX_COLLECTION_RENAMES
        and not name.startswith("system.")
    )
    status = "ok" if not legacy_suffix_collections and not unexpected_collections else "warn"
    return {
        "status": status,
        "visible_collection_count": len(visible_names),
        "canonical_collection_count": len(canonical_collections),
        "legacy_suffix_collection_count": len(legacy_suffix_collections),
        "unexpected_collection_count": len(unexpected_collections),
        "legacy_suffix_collections": legacy_suffix_collections,
        "unexpected_collections": unexpected_collections,
    }

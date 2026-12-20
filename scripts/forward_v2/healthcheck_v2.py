from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from ullebets_v2.config import V2Config, load_dotenv_map
from ullebets_v2.formula_journal.registry import DEFAULT_REGISTRY_PATH, frozen_model_registry_by_id, load_formula_registry
from ullebets_v2.verification.forward_day import audit_forward_day
from ullebets_v2.odds.service import inspect_fixture_target_window_from_database
from ullebets_v2.parity.reports import build_audit_report_row, build_health_report_row, materialize_parity_rows
from ullebets_v2.safety import ensure_v2_database
from ullebets_v2.source_connectivity.service import run_source_connectivity_audit
from ullebets_v2.storage.collections import inspect_collection_name_contract
from ullebets_v2.storage.indexes import build_core_index_plan
from ullebets_v2.storage.mongo import get_database, list_database_names, ping_database
from ullebets_v2.verification.automation import (
    inspect_env_example,
    inspect_workflow_directory,
    summarize_legacy_dependency_contract,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a no-side-effect healthcheck over the Ullebets V2 backend contract.")
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--ping-db", action="store_true")
    parser.add_argument("--check-fixture-db", action="store_true")
    parser.add_argument("--forward-date", type=date.fromisoformat, help="Audit this Stockholm match date instead of yesterday")
    parser.add_argument("--check-connectivity", action="store_true")
    parser.add_argument("--test-date")
    parser.add_argument("--category-id", default="34")
    parser.add_argument("--match-ids", default="15235566,14065562,14083306")
    parser.add_argument("--max-keys", type=int, default=10)
    parser.add_argument("--max-days-ahead", type=int, default=7)
    return parser.parse_args()


def _merge_env(config: V2Config) -> dict[str, str]:
    merged = dict(load_dotenv_map(config.env_file))
    merged.update({key: value for key, value in os.environ.items() if value})
    return merged


def _build_contract_findings(
    *,
    workflow_report: dict,
    env_report: dict,
    database_role_report: dict,
    legacy_dependency_report: dict,
    old_repo_exists: bool,
) -> tuple[str, list[str]]:
    findings: list[str] = []
    if workflow_report["missing_parity_files"]:
        findings.append("missing_workflow_replacements")
    if workflow_report["missing_helper_files"]:
        findings.append("missing_workflow_helpers")
    if workflow_report.get("invalid_content_files"):
        findings.append("workflow_content_mismatches")
    if env_report["missing_required_keys"]:
        findings.append("missing_env_example_keys")
    if env_report.get("mongo_db") != "ullebets_v2":
        findings.append("env_example_mongodb_db_not_v2")
    if database_role_report["conflicts"]:
        findings.append("database_role_conflicts")
    if legacy_dependency_report["default_runtime_blocker_count"]:
        findings.append("default_runtime_has_legacy_dependencies")
    if legacy_dependency_report["checkout_mismatch_count"]:
        findings.append("workflow_legacy_checkout_mismatches")
    if not old_repo_exists and legacy_dependency_report["default_runtime_old_repo_blocker_count"]:
        findings.append("legacy_repo_missing_for_default_runtime")
    return ("ok" if not findings else "warn"), findings


def _build_database_role_report(config: V2Config, *, visible_databases: list[str] | None = None) -> dict[str, object]:
    roles = config.database_roles()
    visible = set(visible_databases or [])
    return {
        "target_db": roles["target"],
        "legacy_app_db": roles["legacy_app"],
        "legacy_unibet_db": roles["legacy_unibet"],
        "conflicts": config.database_role_conflicts(),
        "role_names_are_distinct": not config.database_role_conflicts(),
        "visible_role_databases": [name for name in roles.values() if name in visible],
        "target_db_exists": roles["target"] in visible if visible_databases is not None else None,
        "legacy_app_db_exists": roles["legacy_app"] in visible if visible_databases is not None else None,
        "legacy_unibet_db_exists": roles["legacy_unibet"] in visible if visible_databases is not None else None,
    }


def main() -> int:
    args = parse_args()
    config = V2Config.from_env(args.repo_root)
    ensure_v2_database(config)
    config.ensure_directories()

    workflow_report = inspect_workflow_directory(config.repo_root / ".github" / "workflows")
    env_report = inspect_env_example(config.repo_root / ".env.example")
    database_role_report = _build_database_role_report(config)
    legacy_dependency_report = summarize_legacy_dependency_contract(
        workflow_report=workflow_report,
        old_repo_exists=config.old_repo_root.exists(),
    )
    contract_status, contract_findings = _build_contract_findings(
        workflow_report=workflow_report,
        env_report=env_report,
        database_role_report=database_role_report,
        legacy_dependency_report=legacy_dependency_report,
        old_repo_exists=config.old_repo_root.exists(),
    )

    payload: dict[str, object] = {
        "overall_status": contract_status,
        "mongo_db": config.mongo_db,
        "database_roles": database_role_report,
        "repo_root": str(config.repo_root),
        "env_file": str(config.env_file),
        "old_repo_root": str(config.old_repo_root),
        "old_repo_root_exists": config.old_repo_root.exists(),
        "data_dir": str(config.data_dir),
        "reports_dir": str(config.reports_dir),
        "index_collection_count": len(build_core_index_plan()),
        "workflow_parity_count": len(materialize_parity_rows()),
        "workflow_files": workflow_report,
        "env_example": env_report,
        "legacy_dependency_contract": legacy_dependency_report,
        "health_contract": build_health_report_row(
            job_name="healthcheck_v2",
            status=contract_status,
            summary="V2 automation and safety contract evaluated without writes.",
            metrics={
                "workflow_missing_count": len(workflow_report["missing_parity_files"]) + len(workflow_report["missing_helper_files"]),
                "workflow_invalid_content_count": len(workflow_report.get("invalid_content_files", [])),
                "workflow_missing_dispatch_dry_run_count": sum(
                    1
                    for row in workflow_report.get("file_reports", [])
                    if row.get("kind") == "parity" and not row.get("workflow_dispatch_dry_run_present", False)
                ),
                "workflow_missing_runner_dry_run_count": sum(
                    1
                    for row in workflow_report.get("file_reports", [])
                    if row.get("kind") == "parity" and not row.get("runner_dry_run_wiring_present", False)
                ),
                "env_missing_count": len(env_report["missing_required_keys"]),
                "database_role_conflict_count": len(database_role_report["conflicts"]),
                "old_repo_root_exists": config.old_repo_root.exists(),
                "default_runtime_legacy_blocker_count": legacy_dependency_report["default_runtime_blocker_count"],
                "legacy_checkout_mismatch_count": legacy_dependency_report["checkout_mismatch_count"],
            },
        ),
        "audit_contract": build_audit_report_row(
            audit_type="automation_contract",
            scope_key="v2-healthcheck",
            status=contract_status,
            findings=contract_findings,
            metrics={
                "workflow_missing_count": len(workflow_report["missing_parity_files"]) + len(workflow_report["missing_helper_files"]),
                "workflow_invalid_content_count": len(workflow_report.get("invalid_content_files", [])),
                "workflow_missing_dispatch_dry_run_count": sum(
                    1
                    for row in workflow_report.get("file_reports", [])
                    if row.get("kind") == "parity" and not row.get("workflow_dispatch_dry_run_present", False)
                ),
                "workflow_missing_runner_dry_run_count": sum(
                    1
                    for row in workflow_report.get("file_reports", [])
                    if row.get("kind") == "parity" and not row.get("runner_dry_run_wiring_present", False)
                ),
                "env_missing_count": len(env_report["missing_required_keys"]),
                "database_role_conflict_count": len(database_role_report["conflicts"]),
                "workflow_existing_count": workflow_report["existing_workflow_count"],
                "default_runtime_legacy_blocker_count": legacy_dependency_report["default_runtime_blocker_count"],
                "legacy_checkout_mismatch_count": legacy_dependency_report["checkout_mismatch_count"],
            },
        ),
    }

    database = None
    if args.ping_db or args.check_fixture_db or args.forward_date:
        database = get_database(config)

    if args.ping_db:
        payload["ping"] = ping_database(config)
        visible_databases = list_database_names(config)
        payload["database_roles"] = _build_database_role_report(config, visible_databases=visible_databases)

    if database is not None:
        payload["collection_contract"] = inspect_collection_name_contract(database)
        if payload["collection_contract"]["status"] != "ok" and payload["overall_status"] == "ok":
            payload["overall_status"] = "warn"

    if args.check_fixture_db and database is not None:
        payload["fixture_window"] = inspect_fixture_target_window_from_database(
            database=database,
            max_days_ahead=args.max_days_ahead,
            forward_only=True,
        )

    if (args.check_fixture_db or args.forward_date) and database is not None:
        day = args.forward_date or datetime.now(ZoneInfo("Europe/Stockholm")).date() - timedelta(days=1)
        registry = load_formula_registry(config.repo_root / DEFAULT_REGISTRY_PATH)
        report = audit_forward_day(database, day, set(frozen_model_registry_by_id(registry)))
        payload["forward_day"] = report
        if report["status"] in {"failed", "partial"}:
            failed = report["status"] == "failed"
            payload["overall_status"] = "failed" if failed else "warn"
            if os.environ.get("GITHUB_ACTIONS") == "true":
                print(f"::{'error' if failed else 'warning'} title=V2 forward {day}::"
                      f"{sum(report['errors'].values())} discrepancies, "
                      f"{len(report['affected'])} fixtures to inspect. See forward_day.")

    if args.check_connectivity:
        summary = run_source_connectivity_audit(
            source_workflow="v2-healthcheck.yml",
            test_date=args.test_date,
            category_id=args.category_id,
            match_ids=[item.strip() for item in str(args.match_ids).split(",") if item.strip()],
            max_keys=args.max_keys,
            env=_merge_env(config),
            dry_run=True,
        )
        payload["source_connectivity"] = {
            "endpoint_count": len(summary["endpoint_results"]),
            "audit_status_counts": summary["audit_status_counts"],
            "health_status_counts": summary["health_status_counts"],
        }
        if summary["audit_status_counts"] != {"ok": 1} and payload["overall_status"] == "ok":
            payload["overall_status"] = "warn"

    print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    return int(payload["overall_status"] == "failed")


if __name__ == "__main__":
    raise SystemExit(main())

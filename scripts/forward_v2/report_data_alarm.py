"""Mirror the public data alarm to one GitHub issue, which emails the repository owner."""
from __future__ import annotations

import argparse
import json
import subprocess
from urllib.error import HTTPError
from urllib.request import urlopen

REPO = "ulle73/ullebets-prod"
URL = "https://ullebets-prod-preview.vercel.app/api/v1/data-alarm"
TITLE = "Larm: datainsamlingen behöver ses över"
OWNER = "github-actions[bot]"
JOBS = {"ingest_fixtures_window": "Hämta matcher", "capture_odds_checkpoints": "Hämta odds",
        "ingest_match_enrichment": "Hämta resultat och statistik", "build_teamprofiles": "Uppdatera lagprofiler",
        "train_count_model": "Träna om modellen", "train_average_model": "Träna om modell 218",
        "place_count_bets": "Spara nya spel", "collect_other_books": "Hämta odds från bet365",
        "backup_database": "Veckokopian av databasen till datorn",
        "closing_watch": "Bevakningen av sista odds före avspark"}
MISSING = {"odds": "odds saknas helt", "last_price": "odds 5–30 minuter före avspark saknas",
           "bet365": "odds från bet365 saknas helt",
           "result": "slutresultat saknas", "statistics": "hörnor, skott eller skott på mål saknas"}

PARTS = {"corner_leagues": "Hörnligorna", "bet365_track": "Uppföljningen av bet365:s odds",
         "style_leagues": "Skott på mål i Scottish Premiership och Primeira Liga",
         "goal_watch": "Bevakningen av måloddsen",
         "bet365_builder": "Alla skottgränser hos bet365"}


def bet_lines(bets):
    lines = [f"- **{PARTS[name]}** har misslyckats i de tre senaste hämtningarna." for name in bets.get("failed_parts", ())]
    lines += [f"- **{row['match']}** ({row['start'][:16].replace('T', ' ')} UTC): {row['bets']} spel är inte rättade. "
              "Matchen kan vara uppskjuten." for row in bets.get("ungraded", ())]
    lines += [f"- **{row['book']}{' i hörnligorna' if row['corner_leagues'] else ' i Skottland och Portugal' if row.get('style_leagues') else ''}**: {row['missing']} av {row['bets']} rättade spel "
              "de senaste tre dagarna saknar sista odds." for row in bets.get("last_odds", ())]
    return lines


def fetch(url=URL):
    try:
        with urlopen(url, timeout=60) as response:
            payload = json.load(response)
    except HTTPError as error:
        # The endpoint answers 503 with the full report when there is an alarm.
        try:
            payload = json.load(error)
        except ValueError:
            payload = {}
    except (OSError, ValueError):
        payload = {}
    return payload if payload.get("status") in ("ok", "alarm") else {"status": "unreachable"}


def body(alarm):
    if alarm["status"] == "unreachable":
        return "Kontrollen kunde inte nås. Webbplatsen eller databasen kan ligga nere."
    lines = [f"- **{JOBS[name]}** har inte lyckats på {alarm['jobs'][name]['age_hours']} timmar "
             f"(gräns {alarm['jobs'][name]['max_hours']})." for name in alarm["stopped_jobs"]]
    lines += [f"- **{row['match']}** ({row['start'][:16].replace('T', ' ')} UTC): "
              + ", ".join(MISSING[item] for item in row["missing"]) + "." for row in alarm["problems"]]
    lines += bet_lines(alarm.get("bets", {}))
    return "\n".join(lines) + "\n\nÄrendet stängs automatiskt när allt är i ordning."


def sync(gh, alarm):
    rows = json.loads(gh("api", f"repos/{REPO}/issues?state=open&per_page=100"))
    # The repository is public. Only touch the issue this job opened itself.
    current = next((r for r in rows if r["title"] == TITLE and r["user"]["login"] == OWNER
                    and "pull_request" not in r), None)
    if alarm["status"] == "ok":
        if not current:
            return "ok"
        gh("issue", "close", str(current["number"]), "--repo", REPO, "--comment", "Allt är i ordning igen.")
        return "closed"
    text = body(alarm)
    if not current:
        gh("issue", "create", "--repo", REPO, "--title", TITLE, "--body", text)
        return "opened"
    if (current["body"] or "").replace("\r\n", "\n").strip() == text.strip():
        return "unchanged"
    # Edits send no notification, so routine updates do not flood the inbox.
    gh("issue", "edit", str(current["number"]), "--repo", REPO, "--body", text)
    return "updated"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    alarm = fetch()

    def gh(*command):
        return subprocess.run(["gh", *command], capture_output=True, check=True,
                              timeout=30, encoding="utf-8").stdout

    print(json.dumps({"status": alarm["status"], "issue": sync(gh, alarm) if args.apply else "dry_run"}))


if __name__ == "__main__":
    main()

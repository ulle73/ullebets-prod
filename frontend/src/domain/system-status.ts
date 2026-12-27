export type StatusRow = Record<string, unknown>;
export type StatusLevel = 'good' | 'warn' | 'bad';
export interface StatusGroup { key: string; name: string; status: string; message: string | null; at: string; runs: number; failed: number; }

const NAMES: Record<string, string> = {
  audit_ev_forward_model: 'Räkna ihop de äldre modellernas spel', backfill_match_enrichment: 'Hämta statistik för äldre matcher', build_matchups_league_avg: 'Räkna ut ligornas snitt',
  build_matchups_score: 'Räkna ut dagens matchups', build_teamprofiles: 'Räkna om lagprofilerna', build_training_exports: 'Göra träningsdata', capture_closing_snapshots: 'Spara sista oddset',
  capture_odds_checkpoints: 'Hämta odds före avspark', clv_tracking: 'Spelen mot sista oddset', closing_capture: 'Sista oddset', collect_other_books: 'Hämta andra spelbolags odds',
  ev_forward_model_performance: 'De äldre modellernas resultat', ev_score_policy_evaluation: 'De äldre strategierna', evaluate_ev_score_archive: 'Pröva de äldre strategierna', fixture_parity: 'Matcherna mot det gamla systemet',
  formula_result_match_v1: 'Rätta formlerna, match för match', forward_bet_settlement: 'Rättning av spel', forward_results: 'Resultatlistan', ingest_fixtures_window: 'Hämta matcher',
  ingest_match_enrichment: 'Hämta matchstatistik', ingest_unibet_odds: 'Hämta Unibets odds', match_enrichment: 'Matchstatistiken', measure_proof: 'Mäta om modellen vet mer än oddset',
  model_snapshot_settlement: 'Rättning av gissningar', odds_checkpoints: 'Odds före avspark', place_count_bets: 'Lägga modellernas spel', refresh_clv_tracking: 'Jämföra spelen med sista oddset',
  refresh_formula_results: 'Räkna om formlernas resultat', refresh_forward_results: 'Uppdatera resultatlistan', refresh_market_bias: 'Räkna hur ofta linorna går över', refresh_matchup_results: 'Rätta matchups',
  settle_forward_bets: 'Rätta spelen', settle_model_snapshots: 'Rätta gissningarna', support_sync: 'Rankingen', sync_support_data: 'Hämta ranking', teamprofiles: 'Lagprofilerna',
  train_average_model: 'Träna Modell 218', train_count_model: 'Träna Dagens modell', training_exports: 'Träningsdata',
};

/** What the checks say in English, the way we would say it. */
const MESSAGES: [RegExp, string][] = [
  [/^Checkpoint capture finished with missing/, 'Några odds saknades eller kom efter avspark.'],
  [/^Support sync completed with missing/, 'Källan saknade en del av rankingen.'],
  [/^Out-of-domain scores excluded/, 'Gissningar utanför det modellen kan räknas inte.'],
  [/^(source_error:league-ranking|missing_league_ranking_rows)$/, 'Rankingen gick inte att hämta.'],
  [/^missing_closing_line_rows_present$/, 'En del spel saknar sista odds.'],
  [/^pending_forward_results_present$/, 'En del spel väntar på resultat.'],
  [/^legacy_(result|win)_mismatches_present$/, 'Skiljer sig från det gamla systemets rättning.'],
  [/^missing old match-for-date/, 'Det gamla systemet har inget att jämföra med.'],
];

const text = (row: StatusRow, keys: string[]): string | null => {
  for (const key of keys) {
    const value = row[key];
    if ((typeof value === 'string' && value) || typeof value === 'number') return String(value);
  }
  return null;
};

export function levelOf(status: string): StatusLevel {
  if (['succeeded', 'success', 'ok', 'healthy', 'verified', 'running'].includes(status)) return 'good';
  return ['failed', 'failure', 'blocked'].includes(status) ? 'bad' : 'warn';
}

function messageOf(row: StatusRow): string | null {
  const findings = Array.isArray(row.findings) ? row.findings.filter((item): item is string => typeof item === 'string') : [];
  const said = findings.length ? findings : [text(row, ['message', 'detail', 'reason', 'summary'])].filter((item): item is string => item !== null);
  return [...new Set(said.map((item) => MESSAGES.find(([pattern]) => pattern.test(item))?.[1] ?? item))].join(' ') || null;
}

const ORDER: StatusLevel[] = ['bad', 'warn', 'good'];
const rank = (status: string) => ORDER.indexOf(levelOf(status));

/** What a run was about: the same job can run for one match or model at a time, and one that went well says nothing of the others. */
const aboutOf = (row: StatusRow) => `${text(row, ['scope_key', 'match_key', 'source_match_key']) ?? ''}|${text((row.target_window ?? {}) as StatusRow, ['model_id', 'match_key']) ?? ''}`;

/** One row for each job, problems first: the worst of how it went last for everything it was about. */
export function groupRuns(rows: StatusRow[]): StatusGroup[] {
  const jobs = new Map<string, Map<string, StatusGroup>>();
  for (const row of rows) {
    const key = text(row, ['job_name', 'check_name', 'audit_type', 'audit_name', 'name', 'report_name']) ?? 'Okänt jobb';
    const status = (text(row, ['status', 'state']) ?? 'unknown').toLowerCase();
    const at = text(row, ['finished_at', 'generated_at', 'updated_at', 'started_at', 'created_at', 'captured_at']) ?? '';
    const job = jobs.get(key) ?? new Map<string, StatusGroup>();
    const about = aboutOf(row);
    const found = job.get(about);
    const run = found && found.at >= at ? found : { key, name: NAMES[key] ?? key, status, message: messageOf(row), at };
    job.set(about, { ...run, runs: (found?.runs ?? 0) + 1, failed: (found?.failed ?? 0) + Number(levelOf(status) === 'bad') });
    jobs.set(key, job);
  }
  return [...jobs.values()].map((job) => {
    const runs = [...job.values()].sort((a, b) => rank(a.status) - rank(b.status) || b.at.localeCompare(a.at));
    const sum = (field: 'runs' | 'failed') => runs.reduce((total, run) => total + run[field], 0);
    return { ...runs[0]!, at: runs.map((run) => run.at).sort().at(-1)!, runs: sum('runs'), failed: sum('failed') };
  }).sort((a, b) => rank(a.status) - rank(b.status) || b.at.localeCompare(a.at));
}

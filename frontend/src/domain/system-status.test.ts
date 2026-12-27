import { expect, it } from 'vitest';
import { groupRuns } from './system-status';

it('shows one row for each job, and never hides what went wrong behind a later run about something else', () => {
  const rows = groupRuns([
    { job_name: 'settle_forward_bets', status: 'succeeded', finished_at: '2026-12-27T03:00:00Z' },
    { job_name: 'settle_forward_bets', status: 'failed', finished_at: '2026-12-27T01:00:00Z' },
    { job_name: 'formula_result_match_v1', match_key: 'a', status: 'failed', finished_at: '2026-12-27T01:00:00Z' },
    { job_name: 'formula_result_match_v1', match_key: 'b', status: 'succeeded', finished_at: '2026-12-27T02:00:00Z' },
    { audit_type: 'support_sync', status: 'warn', findings: ['source_error:league-ranking', 'missing_league_ranking_rows'], generated_at: '2026-12-26T00:00:00Z' },
  ]);
  expect(rows.map((row) => [row.key, row.status, row.runs, row.failed])).toEqual([
    ['formula_result_match_v1', 'failed', 2, 1], ['support_sync', 'warn', 1, 0], ['settle_forward_bets', 'succeeded', 2, 1],
  ]);
  expect(rows[1]!.message).toBe('Rankingen gick inte att hämta.');
  expect(rows[0]!.at).toBe('2026-12-27T02:00:00Z');
});

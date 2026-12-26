/**
 * Minutes the referee announces as added time, mean per league. Measured 2026-12-26 with scripts/offline_v2/measure_added_time.py on 1,407
 * played matches in seven leagues. `now` is since 15 September 2026, `before` the matches from the autumn of 2025 until then.
 * Run the script again to refresh the numbers.
 */
export interface AddedTime { league: string; first: number; now: number; before: number }

export const ADDED_TIME: AddedTime[] = [
  { league: 'Brasileirão Série A', first: 4.13, now: 5.99, before: 5.72 },
  { league: 'Premier League', first: 2.62, now: 5.08, before: 5.47 },
  { league: 'Ligue 1', first: 2.61, now: 4.96, before: 5.23 },
  { league: 'La Liga', first: 2.30, now: 4.52, before: 5.04 },
  { league: 'A-League Men', first: 2.48, now: 4.39, before: 4.81 },
  { league: 'Serie A', first: 1.76, now: 4.03, before: 4.83 },
  { league: 'Bundesliga', first: 2.68, now: 3.62, before: 5.10 },
];

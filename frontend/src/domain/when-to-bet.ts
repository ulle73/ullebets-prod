/**
 * How Unibet's odds move from three days (60-84 hours) to a few hours (2-6) before kickoff, on the same line.
 * Measured 2026-12-26 with scripts/offline_v2/test_odds_moves.py on 399 matches since the end of July 2026 in seven leagues (354-399 a row).
 * `down` and `up`: share of the matches where the odds moved by 5 % or more, in percent. `change`: mean change of the odds, in percent.
 * `way`: only where the change is certain (z >= 3, same way in both halves of the matches, at least half a percentage point of chance);
 * "none" where the whole 95 % interval is smaller than that. One team's shots on target: the mean of the home and the away team.
 * Run the script again to refresh the numbers.
 */
export type Way = 'down' | 'up' | 'none';
export interface OddsDrift { bet: string; way: Way; down: number; up: number; change: number }

export const ODDS_DRIFT: OddsDrift[] = [
  { bet: 'Över skott på mål', way: 'down', down: 36, up: 21, change: -2.3 },
  { bet: 'Över räddningar', way: 'down', down: 36, up: 20, change: -2.4 },
  { bet: 'Över ett lags skott på mål', way: 'down', down: 35, up: 22, change: -1.7 },
  { bet: 'Över mål', way: 'down', down: 19, up: 11, change: -1.0 },
  { bet: 'Över hörnor', way: 'up', down: 12, up: 23, change: 1.2 },
  { bet: 'Hemmalaget vinner', way: 'none', down: 16, up: 22, change: 0.9 },
  { bet: 'Hemmalaget får flest hörnor', way: 'none', down: 12, up: 17, change: 0.4 },
  { bet: 'Båda lagen gör mål', way: 'none', down: 8, up: 5, change: -0.4 },
];

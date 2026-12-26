import type { GoalRate } from './habits';

/**
 * Chance of 1X2 from the clock, the score and the teams' earlier goals and xG.
 * Numbers and check: scripts/offline_v2/test_live_goals.py. On 558 matches that were not used to set them, it beat the same
 * count with two average teams (z 5.1) and was at most 4.7 points off. The chance of more goals did not pass and is not shown.
 */
const LATE = 0.6;
const PACE = Array.from({ length: 90 }, (_, minute) => (1 + (LATE * minute) / 90) * (minute === 44 ? 2.5 : minute === 89 ? 6 : 1));
const ALL = PACE.reduce((sum, part) => sum + part, 0);
const MOST = 9;
/** The minutes the chance held in. Before kick-off it missed its limit (scripts/offline_v2/test_goals_before.py). */
export const TESTED = { from: 15, to: 75 };

export const goalsBefore = (home: GoalRate, away: GoalRate): [number, number] => [home.home * home.scored * away.given, home.away * away.scored * home.given];

export interface ResultChance { home: number; draw: number; away: number; }

export function resultChance({ before, minute, goals }: { before: [number, number]; minute: number; goals: [number, number] }): ResultChance {
  // Minute by minute, at most one goal for each team in one step, as in the test.
  let grid: number[][] = Array.from({ length: MOST }, (_, h) => Array.from({ length: MOST }, (__, a) => (h + a === 0 ? 1 : 0)));
  for (const part of PACE.slice(minute)) {
    const [home, away] = [(before[0] * part) / ALL, (before[1] * part) / ALL];
    grid = grid.map((row, h) => row.map((now, a) => now * (1 - (h < MOST - 1 ? home : 0) - (a < MOST - 1 ? away : 0))
      + (grid[h - 1]?.[a] ?? 0) * home + (row[a - 1] ?? 0) * away));
  }
  const out = { home: 0, draw: 0, away: 0 };
  let total = 0;
  grid.forEach((row, h) => row.forEach((p, a) => {
    const lead = goals[0] + h - goals[1] - a;
    out[lead > 0 ? 'home' : lead < 0 ? 'away' : 'draw'] += p;
    total += p;
  }));
  return { home: out.home / total, draw: out.draw / total, away: out.away / total };
}

import type { CountStat } from './habits';

/**
 * Chance of over and under for one team's count, from the count to expect.
 * Numbers and check: scripts/offline_v2/test_count_lines.py. On 969 later matches the chances were at most 2.4 points off for tackles
 * and 2.0 for throw-ins. Goal kicks, and both teams together, did not pass and have no chance here.
 */
const SPREAD: Partial<Record<CountStat, number>> = { totalTackle: 0.0304, throwIns: 0.0371 };
/** Lines this far below and above the expected count were tested. */
const STEPS = [-3, -2, -1, 0, 1, 2, 3];

export const hasLines = (stat: CountStat) => stat in SPREAD;
export const testedLines = (expected: number) => STEPS.map((step) => Math.floor(expected) + step + 0.5).filter((line) => line > 0);

/** Negative binomial with variance expected + spread * expected². */
export function countOver(stat: CountStat, expected: number, line: number): number {
  const size = 1 / SPREAD[stat]!;
  const more = expected / (size + expected);
  let chance = (1 - more) ** size;
  let under = 0;
  for (let k = 0; k <= Math.floor(line); k += 1) {
    under += chance;
    chance *= ((size + k) / (k + 1)) * more;
  }
  return Math.max(0, 1 - under);
}

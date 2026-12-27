import { count } from './count-bets';
import { chanceOf, fair, lineText, solve, type GoalRow } from './goal-bets';

type Line = [line: number, over: number, under: number];
type Three = [home: number, draw: number, away: number];
interface CornerPart { most: Three | null; totals: Line[]; home: Line[]; away: Line[]; }
/** Unibet's odds on corner bets, in the order Unibet lists the teams. */
export interface CornerBets {
  home: string; away: string; fetchedAt: string | null;
  /** Corners added to the home team, then home, draw, away. */
  handicap: [number, number, number, number][];
  whole: CornerPart; first: CornerPart; second: CornerPart;
}
export type CornerKind = 'total' | 'team' | 'most' | 'handicap' | 'first' | 'second';
type Grid = number[][];

/**
 * scripts/offline_v2/test_corner_bets.py: on 611 matches the chances of every kind were at most 2.5 points off in every fifth.
 * The share before the break is from 519 earlier matches. The two spreads are the test's own choice among its 25, here made on all 611 matches.
 */
const BEFORE_BREAK = 0.470;
const SPREAD = 0.02;
const WEIGHT = 15;
const TOP = 31;
const NUMBERS = Array.from({ length: TOP }, (_, n) => n);

/** Negative binomial: the chance of 0, 1, 2 ... corners in the match. */
function totals(mean: number): number[] {
  const size = 1 / SPREAD;
  const all = [(size / (size + mean)) ** size];
  for (let n = 0; n < 2 * TOP - 2; n += 1) all.push(all[n]! * (n + size) / (n + 1) * mean / (size + mean));
  return all;
}

/** The chance of every pair of corner counts, when each corner goes to the home team with this share, spread as a beta-binomial. */
function pairs(total: number[], share: number): Grid {
  const [a, b] = [share * WEIGHT, (1 - share) * WEIGHT];
  const grid = NUMBERS.map(() => NUMBERS.map(() => 0));
  let none = 1;
  total.forEach((chance, t) => {
    if (t) none *= (b + t - 1) / (a + b + t - 1);
    let part = none;
    for (let h = 0; h <= t; h += 1) {
      if (h < TOP && t - h < TOP) grid[h]![t - h] = chance * part;
      part *= (t - h) / (h + 1) * (a + h) / (b + t - h - 1);
    }
  });
  return grid;
}

/** The counts that agree with Unibet's most even line on the total and on each team. */
export function fitCorners({ whole }: CornerBets): Grid | null {
  const even = (lines: Line[]) => {
    const line = [...lines].sort((x, y) => Math.abs(x[1] - x[2]) - Math.abs(y[1] - y[2]) || x[0] - y[0])[0];
    return line && [line[0], fair([line[1], line[2]])[0]!] as const;
  };
  const [all, home, away] = [even(whole.totals), even(whole.home), even(whole.away)];
  if (!all || !home || !away) return null;
  const total = totals(solve((mean) => totals(mean).reduce((sum, chance, n) => sum + (n > all[0] ? chance : 0), 0) - all[1], 3, 22));
  const share = solve((value) => {
    const grid = pairs(total, value);
    return (chanceOf(grid, (h) => h > home[0]) - home[1]) - (chanceOf(grid, (_, a) => a > away[0]) - away[1]);
  }, 0.08, 0.92);
  const grid = pairs(total, share);
  const sum = chanceOf(grid, () => true);
  return grid.map((row) => row.map((value) => value / sum));
}

/** The counts in one half, when every corner falls there with the same chance. */
export function halfOf(grid: Grid, half: 'first' | 'second'): Grid {
  const p = half === 'first' ? BEFORE_BREAK : 1 - BEFORE_BREAK;
  const thin = NUMBERS.map((n) => {
    const row = NUMBERS.map(() => 0);
    let chance = (1 - p) ** n;
    for (let k = 0; k <= n; k += 1) { row[k] = chance; chance *= (n - k) / (k + 1) * p / (1 - p); }
    return row;
  });
  const across = grid.map((row) => NUMBERS.map((j) => row.reduce((sum, value, a) => sum + value * thin[a]![j]!, 0)));
  return NUMBERS.map((i) => NUMBERS.map((j) => across.reduce((sum, row, h) => sum + row[j]! * thin[h]![i]!, 0)));
}

export function cornerRows(bets: CornerBets, grid: Grid, kind: CornerKind): GoalRow[] {
  const { home, away } = bets;
  const half = kind === 'first' || kind === 'second';
  const [part, counts] = half ? [bets[kind], halfOf(grid, kind)] : [bets.whole, grid];
  const row = (name: string, wins: (h: number, a: number) => boolean, odds: number, group?: string): GoalRow => ({ name, chance: chanceOf(counts, wins), odds, ...(group ? { group } : {}) });
  const lines = (all: Line[], corners: (h: number, a: number) => number, group?: string) => all.flatMap(([line, over, under]) => [
    row(`Över ${count(line)} hörnor`, (h, a) => corners(h, a) > line, over, group), row(`Under ${count(line)} hörnor`, (h, a) => corners(h, a) < line, under, group)]);
  const most = () => (part.most ? [row(`${home} får flest`, (h, a) => h > a, part.most[0]), row('Lika många', (h, a) => h === a, part.most[1]), row(`${away} får flest`, (h, a) => h < a, part.most[2])] : []);
  const total = () => lines(part.totals, (h, a) => h + a);
  const team = () => [...lines(part.home, (h) => h, home), ...lines(part.away, (_, a) => a, away)];
  if (kind === 'total') return total();
  if (kind === 'team') return team();
  if (kind === 'most') return most();
  if (kind === 'handicap') return bets.handicap.flatMap(([line, one, draw, two]) => [
    row(`${home} ${lineText(line)}`, (h, a) => h + line > a, one), row('Lika många', (h, a) => h + line === a, draw, `med ${home} ${lineText(line)}`), row(`${away} ${lineText(-line)}`, (h, a) => h + line < a, two)]);
  return [...most(), ...total(), ...team()];
}

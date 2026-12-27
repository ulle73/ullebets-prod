import { count } from './count-bets';

/** Unibet's odds on goal bets, in the order Unibet lists the teams. */
export interface GoalBets {
  home: string; away: string; fetchedAt: string | null;
  three: [number, number, number]; both: [number, number] | null; double: [number, number, number] | null;
  /** Line, over, under. */
  totals: [number, number, number][]; homeGoals: [number, number, number][]; awayGoals: [number, number, number][];
  /** Goals added to the home team, then home, draw, away. */
  handicap: [number, number, number, number][];
  scores: [number, number, number][];
  /** Name and odds on the player to score, lowest odds first. */
  scorers?: [string, number][];
  /** The same for an assist, and for a goal or an assist. */
  assists?: [string, number][]; involved?: [string, number][];
}

/**
 * The chance that a player who starts scores, by Unibet's odds.
 * scripts/offline_v2/test_shooter_prices_exact.py: fitted on half of 621 matches, at most 1.4 points off in every group in the later half.
 * Never more than the odds themselves say: under about 1.3 the curve would, and too few prices are that short to test it.
 */
export const scorerChance = (odds: number) => playerChance('scorers', odds);

export type PlayerBet = 'scorers' | 'assists' | 'involved';
/** Assists and "goal or assist": scripts/offline_v2/test_assists.py, the same method and matches, at most 2.0 points off in every group. */
const CURVES: Record<PlayerBet, [level: number, slope: number]> = { scorers: [0.2723, 1.2319], assists: [0.7693, 1.0045], involved: [0.3994, 1.1497] };
export const playerChance = (bet: PlayerBet, odds: number) => Math.min(1 / odds, 1 / (1 + Math.exp(CURVES[bet][0] + CURVES[bet][1] * Math.log(odds - 1))));

export type GoalKind = 'scores' | 'goals' | 'team' | 'handicap' | 'other';
export interface GoalRow { name: string; group?: string; chance: number; odds: number | null; }
type Grid = number[][];

const TOP = 13;
const NUMBERS = Array.from({ length: TOP }, (_, n) => n);

/** The chance of every score from two goal rates, with the low scores tied together (Dixon and Coles). */
export function scoreGrid(home: number, away: number, tie: number): Grid {
  const poisson = (rate: number) => NUMBERS.reduce<number[]>((all, n) => [...all, n ? all[n - 1]! * rate / n : Math.exp(-rate)], []);
  const [h, a] = [poisson(home), poisson(away)];
  const change = (i: number, j: number) => (i > 1 || j > 1 ? 1 : i === 0 && j === 0 ? 1 - home * away * tie : i === 0 ? 1 + home * tie : j === 0 ? 1 + away * tie : 1 - tie);
  const grid = h.map((p, i) => a.map((q, j) => Math.max(0, p * q * change(i, j))));
  const sum = grid.flat().reduce((total, value) => total + value, 0);
  return grid.map((row) => row.map((value) => value / sum));
}

export const chanceOf = (grid: Grid, wins: (home: number, away: number) => boolean) => grid.reduce((total, row, i) => total + row.reduce((part, value, j) => part + (wins(i, j) ? value : 0), 0), 0);

/** The chances in the odds, with the fee taken off evenly. */
const fair = (odds: number[]) => { const sum = odds.reduce((total, value) => total + 1 / value, 0); return odds.map((value) => 1 / value / sum); };
const det = (m: number[][]) => m[0]![0]! * (m[1]![1]! * m[2]![2]! - m[1]![2]! * m[2]![1]!) - m[0]![1]! * (m[1]![0]! * m[2]![2]! - m[1]![2]! * m[2]![0]!) + m[0]![2]! * (m[1]![0]! * m[2]![1]! - m[1]![1]! * m[2]![0]!);

/**
 * The scores that agree with the two bets Unibet charges least for: 1X2 and the most even line on total goals.
 * scripts/offline_v2/test_goal_bets.py: on 631 matches the chances of the other goal bets were at most 5 points off in every fifth.
 */
export function fitScores(bets: GoalBets): Grid | null {
  const line = [...bets.totals].sort((a, b) => Math.abs(a[1] - a[2]) - Math.abs(b[1] - b[2]))[0];
  if (!line) return null;
  const [win, draw] = fair(bets.three);
  const wanted = [win!, draw!, fair([line[1], line[2]])[0]!];
  const at = (x: number[]) => scoreGrid(Math.exp(x[0]!), Math.exp(x[1]!), x[2]!);
  const off = (x: number[]) => { const g = at(x); return [chanceOf(g, (h, a) => h > a), chanceOf(g, (h, a) => h === a), chanceOf(g, (h, a) => h + a > line[0])].map((value, i) => value - wanted[i]!); };
  let x = [0.3, 0.1, 0];
  for (let round = 0; round < 40; round += 1) {
    const now = off(x);
    if (Math.max(...now.map(Math.abs)) < 1e-7) break;
    const slope = [0, 1, 2].map((k) => off(x.map((value, i) => (i === k ? value + 1e-5 : value))).map((value, i) => (value - now[i]!) / 1e-5));
    const matrix = [0, 1, 2].map((i) => [0, 1, 2].map((k) => slope[k]![i]!));
    const whole = det(matrix);
    if (Math.abs(whole) < 1e-12) break;
    x = x.map((value, k) => {
      const step = -det(matrix.map((row, i) => row.map((cell, j) => (j === k ? now[i]! : cell)))) / whole;
      return Math.min(k < 2 ? 2 : 0.3, Math.max(k < 2 ? -3 : -0.3, value + Math.min(0.5, Math.max(-0.5, step))));
    });
  }
  return Math.max(...off(x).map(Math.abs)) < 0.02 ? at(x) : null;
}

/** Of 100 staked. Below zero is shown as zero: no such group of bets gave a profit in the test. */
export const keeps = ({ chance, odds }: GoalRow) => (odds === null ? null : Math.max(0, Math.round(100 * (1 - chance * odds))));

const lineText = (line: number) => `${line > 0 ? '+' : '−'}${Math.abs(line)}`;

/** Draw no bet, and win with both teams scoring, are left out: their chances were too far off in the test. */
export function goalRows(bets: GoalBets, grid: Grid, kind: GoalKind): GoalRow[] {
  const row = (name: string, wins: (home: number, away: number) => boolean, odds: number | null, group?: string): GoalRow => ({ name, chance: chanceOf(grid, wins), odds, ...(group ? { group } : {}) });
  const { home, away } = bets;
  const lines = (rows: [number, number, number][], goals: (h: number, a: number) => number, group?: string) => rows.flatMap(([line, over, under]) => [
    row(`Över ${count(line)}`, (h, a) => goals(h, a) > line, over, group), row(`Under ${count(line)}`, (h, a) => goals(h, a) < line, under, group)]);
  if (kind === 'goals') return lines(bets.totals, (h, a) => h + a);
  if (kind === 'team') return [...lines(bets.homeGoals, (h) => h, home), ...lines(bets.awayGoals, (_, a) => a, away)];
  if (kind === 'handicap') return bets.handicap.flatMap(([line, one, draw, two]) => [
    row(`${home} ${lineText(line)}`, (h, a) => h + line > a, one), row('Oavgjort', (h, a) => h + line === a, draw, `med ${home} ${lineText(line)}`), row(`${away} ${lineText(-line)}`, (h, a) => h + line < a, two)]);
  if (kind === 'scores') return bets.scores.map(([x, y, odds]) => row(`${x}–${y}`, (h, a) => h === x && a === y, odds)).sort((a, b) => b.chance - a.chance);
  return [
    row('Båda gör mål', (h, a) => h > 0 && a > 0, bets.both?.[0] ?? null), row('Båda gör inte mål', (h, a) => h === 0 || a === 0, bets.both?.[1] ?? null),
    row(`${home} eller oavgjort`, (h, a) => h >= a, bets.double?.[0] ?? null), row(`${home} eller ${away}`, (h, a) => h !== a, bets.double?.[1] ?? null), row(`Oavgjort eller ${away}`, (h, a) => h <= a, bets.double?.[2] ?? null),
    row(`${home} vinner utan insläppt mål`, (h, a) => h > 0 && a === 0, null), row(`${away} vinner utan insläppt mål`, (h, a) => a > 0 && h === 0, null),
  ];
}

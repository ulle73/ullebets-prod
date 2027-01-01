import type { PriceSide } from './prices';

export type Book = 'bet365' | 'unibet';
export interface BookOdds { over: number | null; under: number | null; offerKey?: string | null; eventId?: string | null; }
export interface BacktestLine { line: number; /** Our chance of over. Null where no model of ours has beaten the odds. */ chance: number | null; bet365?: BookOdds; unibet?: BookOdds; }
export interface BacktestPart {
  statKey: string; period: string; scope: string;
  /** Which model counted, and what it expects. */
  model: string | null; expected: number | null;
  /** The value a bet needs before the model's own rule takes it. Null when the rule takes none there or has not been tried against odds. */
  least: number | null;
  bet365At: string | null;
  lines: BacktestLine[];
}
export interface Backtest { builtAt: string | null; parts: BacktestPart[]; }

export interface Offered { part: BacktestPart; line: BacktestLine; side: PriceSide; book: Book; odds: number; ev: number | null; }

export const BOOKS: Record<Book, string> = { bet365: 'bet365', unibet: 'Unibet' };
export const SIDES: Record<PriceSide, string> = { over: 'Över', under: 'Under' };
const PLAYED = [1.5, 4] as const;

export const chanceOf = (line: BacktestLine, side: PriceSide) => (line.chance === null ? null : side === 'over' ? line.chance : 1 - line.chance);

export function offered(part: BacktestPart, line: BacktestLine, side: PriceSide, book: Book): Offered | null {
  const odds = line[book]?.[side] ?? null;
  const chance = chanceOf(line, side);
  return odds === null ? null : { part, line, side, book, odds, ev: chance === null ? null : chance * odds - 1 };
}

/** The bookmaker that pays more on a side of a line. None when only one sells it or both pay the same. */
export function payingMost(line: BacktestLine, side: PriceSide): Book | null {
  const [ours, theirs] = [line.bet365?.[side], line.unibet?.[side]];
  return !ours || !theirs || ours === theirs ? null : ours > theirs ? 'bet365' : 'unibet';
}

/** The chance of over that the odds themselves say, to find the lines nearest even odds. */
function said(line: BacktestLine): number {
  const { over = null, under = null } = line.bet365 ?? line.unibet ?? {};
  if (over && under) return under / (over + under);
  return over ? 1 / over : under ? 1 - 1 / under : 0;
}

/** The lines nearest even odds, in order of the line. */
export function nearest(lines: BacktestLine[], size: number): BacktestLine[] {
  return [...lines].sort((a, b) => Math.abs(said(a) - 0.5) - Math.abs(said(b) - 0.5)).slice(0, size).sort((a, b) => a.line - b.line);
}

/** What the models themselves would play: on each part the one bet worth most, at the bookmaker that pays most. */
export function bestBets(parts: BacktestPart[]): Offered[] {
  return parts.flatMap((part) => {
    const least = part.least;
    if (least === null) return [];
    const found = part.lines.flatMap((line) => (['over', 'under'] as const).flatMap((side) => (['bet365', 'unibet'] as const).flatMap((book) => offered(part, line, side, book) ?? [])))
      // Model 218 was proven on both sides at bet365, but only on over at Unibet.
      .filter((bet) => !(part.model === 'average_218' && bet.book === 'unibet' && bet.side === 'under'))
      .filter((bet) => bet.odds >= PLAYED[0] && bet.odds <= PLAYED[1] && bet.ev !== null && bet.ev > 0 && bet.ev >= least);
    return found.sort((a, b) => b.ev! - a.ev!).slice(0, 1);
  }).sort((a, b) => b.ev! - a.ev!);
}

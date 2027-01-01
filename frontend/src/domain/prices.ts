import type { CornerBets } from './corner-bets';
import type { GoalBets } from './goal-bets';
import type { OtherLines } from './other-books';

export type PriceSide = 'over' | 'under';
/** Time of the capture, odds on over and odds on under. */
export type PricePoint = [string, number | null, number | null];

export interface EarlierMatch {
  id: string; date: string; at: number; opponent: string | null; venue: 'home' | 'away';
  /** Statistic and period, then the team's own count and the opponent's. */
  counts: Record<string, Record<string, [number, number | null]>>;
}

export interface MatchPrices {
  otherLines?: OtherLines | null;
  /** Null once the match has started, or without 1X2 and total goals. */
  goalBets?: GoalBets | null;
  /** Null once the match has started, or without lines on the total and each team. */
  cornerBets?: CornerBets | null;
  matchKey: string; eventUrl: string | null;
  earlier: { home: EarlierMatch[]; away: EarlierMatch[] };
  lines: Record<string, { history: PricePoint[]; links: Partial<Record<PriceSide, string>> }>;
}

export interface Move { at: string; odds: number; }

export function moves(history: PricePoint[] | undefined, side: PriceSide): Move[] {
  return (history ?? []).flatMap(([at, over, under]) => {
    const odds = side === 'over' ? over : under;
    return odds === null ? [] : [{ at, odds }];
  });
}

/** The key the odds are stored under. Bets are always on the whole match and half lines. */
export const betOfferKey = (bet: { matchKey: string; stat: string; scope: string; line: number }) =>
  `${bet.matchKey}|${bet.stat}|${bet.scope === 'all' ? 'total' : bet.scope}|ALL|${bet.line}`;

export interface Earlier { id: string; at: number; team: 'home' | 'away'; opponent: string | null; value: number; }
/** whose: the team's own count, what it lets its opponents have, or both together. */
export interface EarlierGroup { team: 'home' | 'away'; whose: 'own' | 'against' | 'both'; rows: Earlier[]; }

/** The earlier matches that are like this one: the home team at home and the away team away, newest first and at most limit of each.
 *  One team: its own count there, and what the opponent lets its opponents have there. Both teams: the count of both together. */
export function earlierGroups(earlier: MatchPrices['earlier'] | undefined, statKey: string, period: string, scope: string, limit = Infinity): EarlierGroup[] {
  if (!earlier) return [];
  const seen = new Set<string>();
  return (scope === 'away' ? ['away', 'home'] as const : ['home', 'away'] as const).flatMap((team): EarlierGroup[] => {
    const whose = scope !== 'home' && scope !== 'away' ? 'both' : scope === team ? 'own' : 'against';
    const rows = earlier[team].filter((match) => match.venue === team && !seen.has(match.id)).sort((a, b) => b.at - a.at).flatMap((match): Earlier[] => {
      const [own, other] = match.counts[statKey]?.[period] ?? [null, null];
      const value = whose === 'own' ? own : whose === 'against' ? other : own === null || other === null ? null : own + other;
      return value === null ? [] : [{ id: match.id, at: match.at, team, opponent: match.opponent, value }];
    }).slice(0, limit);
    // When the two have met here before, that match counts once.
    for (const row of rows) seen.add(row.id);
    return rows.length ? [{ team, whose, rows }] : [];
  });
}

/** How many of the matches the side would have won. */
export const hitsOf = (rows: { value: number }[], line: number, side: PriceSide) => rows.filter((row) => (side === 'over' ? row.value > line : row.value < line)).length;

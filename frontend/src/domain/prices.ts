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

export interface Earlier { id: string; date: string; at: number; team: 'home' | 'away'; venue: 'home' | 'away'; opponent: string | null; value: number; }

/** The count in every earlier match that says something about the line, newest first. For the match total both teams' matches count, each match once. */
export function earlierCounts(earlier: MatchPrices['earlier'] | undefined, statKey: string, period: string, scope: string): Earlier[] {
  if (!earlier) return [];
  const teams = scope === 'home' || scope === 'away' ? [scope] as const : ['home', 'away'] as const;
  const seen = new Set<string>();
  const rows: Earlier[] = [];
  for (const team of teams) {
    for (const match of earlier[team]) {
      const counts = match.counts[statKey]?.[period];
      if (!counts || seen.has(match.id)) continue;
      const [own, other] = counts;
      if (teams.length > 1 && other === null) continue;
      seen.add(match.id);
      rows.push({ id: match.id, date: match.date, at: match.at, team, venue: match.venue, opponent: match.opponent, value: teams.length > 1 ? own + (other ?? 0) : own });
    }
  }
  return rows.sort((a, b) => b.at - a.at);
}

export const wentOver = (rows: { value: number }[], line: number) => rows.filter((row) => row.value > line).length;

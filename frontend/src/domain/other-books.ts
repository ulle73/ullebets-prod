import type { MarketOffer } from './types';

export interface OtherLine { statKey: string; scope: string; line: number; over: number | null; under: number | null; }
export interface OtherLines { at: string; rows: OtherLine[]; }
/** Chances in the odds of the bookmakers with the lowest margin, the margin taken off. */
export interface MarketResult { at: string; home: number; draw: number; away: number; over25: number | null; }
export interface OtherBooks { lines: OtherLines | null; result: MarketResult | null; }

export interface Compared {
  key: string; statKey: string; scope: string; line: number; side: 'over' | 'under';
  unibet: number | null; bet365: number; /** The odds where the bet breaks even if model 218 is right. */ even: number | null;
  /** Who pays more. Empty when only one has the line, when they are equal or when the odds were read too far apart. */
  best: 'unibet' | 'bet365' | null;
}

/** Odds move. Further apart than this, a difference says more about the time than about the bookmaker. */
export const COMPARABLE = 3 * 3_600_000;
const STATS = ['totalShots', 'shotsOnGoal', 'cornerKicks'];
const SCOPES = ['total', 'home', 'away'];

/** Every price bet365 has, beside Unibet's on the same line. */
export function compareBooks(offers: MarketOffer[], other: OtherLines): Compared[] {
  const rows = [...other.rows].sort((a, b) => STATS.indexOf(a.statKey) - STATS.indexOf(b.statKey) || SCOPES.indexOf(a.scope) - SCOPES.indexOf(b.scope) || a.line - b.line);
  return rows.flatMap((row) => {
    const offer = offers.find((o) => o.period === 'ALL' && o.statKey === row.statKey && (o.scope === 'all' ? 'total' : o.scope) === row.scope && o.line === row.line);
    const close = Boolean(offer?.updatedAt) && Math.abs(Date.parse(offer!.updatedAt!) - Date.parse(other.at)) <= COMPARABLE;
    return (['over', 'under'] as const).flatMap((side): Compared[] => {
      const bet365 = row[side];
      if (bet365 === null) return [];
      const unibet = (side === 'over' ? offer?.overOdds : offer?.underOdds) ?? null;
      const chance = side === 'over' ? offer?.average?.overProbability : offer?.average?.underProbability;
      return [{
        key: `${row.statKey} ${row.scope} ${row.line} ${side}`, statKey: row.statKey, scope: row.scope, line: row.line, side, unibet, bet365, even: chance ? 1 / chance : null,
        best: !close || unibet === null || unibet === bet365 ? null : unibet > bet365 ? 'unibet' : 'bet365',
      }];
    });
  });
}

export interface StandingsRow {
  position: number; teamKey: string; teamName: string;
  played: number; won: number; drawn: number; lost: number;
  scored: number; conceded: number; points: number;
  /** Goals the chances were worth over the season. */
  expectedScored: number | null; expectedConceded: number | null;
  zone: string | null;
}
export interface Standings { fetchedAt: string; rows: StandingsRow[] }

const ZONES: Record<string, string> = {
  'Champions League Qualification': 'Kval till Champions League',
  'Europa League Qualification': 'Kval till Europa League',
  'Conference League Qualification': 'Kval till Conference League',
  'Copa Libertadores Qualification': 'Kval till Copa Libertadores',
  Relegation: 'Nedflyttning', 'Relegation Playoffs': 'Nedflyttningskval',
  Promotion: 'Uppflyttning', 'Promotion Playoffs': 'Uppflyttningskval',
  Playoffs: 'Slutspel', 'Qualification Playoffs': 'Kval till slutspel',
};

export const zoneSide = (zone: string | null) => (!zone ? '' : zone.startsWith('Relegation') ? 'down' : 'up');

/** Neighbouring places with the same outcome, e.g. "1–4 Champions League". */
export function zoneGroups(rows: StandingsRow[]) {
  const groups: { from: number; to: number; name: string; side: string }[] = [];
  for (const row of rows) {
    if (!row.zone) continue;
    const name = ZONES[row.zone] ?? row.zone;
    const last = groups[groups.length - 1];
    if (last && last.name === name && last.to === row.position - 1) last.to = row.position;
    else groups.push({ from: row.position, to: row.position, name, side: zoneSide(row.zone) });
  }
  return groups;
}

export const goalGap = (row: StandingsRow) => row.scored - row.conceded;
export const expectedGap = (row: StandingsRow) =>
  row.expectedScored === null || row.expectedConceded === null ? null : row.expectedScored - row.expectedConceded;

/** The teams furthest above and below what their chances were worth, when the gap is at least `least` goals. */
export function furthestFromChances(rows: StandingsRow[], least = 3) {
  const gaps = rows.flatMap((row) => { const expected = expectedGap(row); return expected === null ? [] : [{ row, gap: goalGap(row) - expected }]; })
    .sort((a, b) => b.gap - a.gap);
  const [best, worst] = [gaps[0], gaps[gaps.length - 1]];
  return { above: best && best.gap >= least ? best : null, below: worst && worst.gap <= -least ? worst : null };
}

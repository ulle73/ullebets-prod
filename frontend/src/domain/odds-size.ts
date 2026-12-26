/**
 * What came back (back) of 100 kr when every bet was taken blindly, by the size of the odds. Measured 2026-12-26 with scripts/offline_v2/test_odds_size.py:
 * last stored Unibet odds before kickoff, 626 matches since the end of July. Only the kinds where short odds passed the test against long ones are
 * shown on their own; 1X2 and shots are in "all" but could not be told apart from chance. Run the script again to refresh the numbers.
 */
export type OddsKind = 'all' | 'goals' | 'corners';
export interface OddsBand { name: string; won: number; back: number; }

const band = (name: string, won: number, back: number): OddsBand => ({ name, won, back });

export const ODDS_KINDS: [OddsKind, string][] = [['all', 'Alla spel'], ['goals', 'Mål'], ['corners', 'Hörnor']];
export const ODDS_SIZE: Record<OddsKind, OddsBand[]> = {
  all: [band('Under 1,50', 76.8, 94.5), band('1,50–2', 55.2, 94.4), band('2–3', 39.3, 93.1), band('3–5', 23.6, 86.6), band('5 och uppåt', 10.7, 75.6)],
  goals: [band('Under 1,50', 81.9, 95.6), band('1,50–2', 55.6, 95), band('2–3', 38.6, 90.1), band('3–5', 23.1, 85.8), band('5 och uppåt', 10, 77.5)],
  corners: [band('Under 1,50', 74.8, 93.7), band('1,50–2', 53.8, 91.7), band('2–3', 37.6, 90.3), band('3–5', 22.9, 83.9), band('5 och uppåt', 12.8, 69)],
};

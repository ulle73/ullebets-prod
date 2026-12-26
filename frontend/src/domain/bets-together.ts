/**
 * How often two bets on the same match go in together, against what their own chances say.
 * Measured 2026-12-26 with scripts/offline_v2/test_bets_together.py: 28 pairs, factors from 202 matches before 15 September 2026, tested on 893
 * later ones. Only pairs that passed, or that showed no connection both before and after, are here. Lines next to what was expected.
 * `given` and `otherwise`: how often the second bet goes in when the first one does and does not, in percent, all matches.
 * `factor`: both in, divided by the product of the two chances, on the later matches. Run the script again to refresh the numbers.
 */
export type Together = 'together' | 'against' | 'apart';
export interface BetPair { first: string; second: string; kind: Together; given: number; otherwise: number; factor: number }

export const BET_PAIRS: BetPair[] = [
  { first: 'Lagets skott på mål', second: 'motståndarens räddningar', kind: 'together', given: 81, otherwise: 15, factor: 1.75 },
  { first: 'Lagets skott', second: 'lagets skott på mål', kind: 'together', given: 68, otherwise: 26, factor: 1.49 },
  { first: 'Lagets skott på mål', second: 'lagets mål', kind: 'together', given: 61, otherwise: 28, factor: 1.42 },
  { first: 'Lagets skott på mål', second: 'laget vinner', kind: 'together', given: 51, otherwise: 27, factor: 1.38 },
  { first: 'Lagets skott', second: 'lagets hörnor', kind: 'together', given: 62, otherwise: 30, factor: 1.37 },
  { first: 'Matchens skott på mål', second: 'över 2,5 mål', kind: 'together', given: 74, otherwise: 40, factor: 1.31 },
  { first: 'Matchens skott', second: 'matchens hörnor', kind: 'together', given: 62, otherwise: 37, factor: 1.26 },
  { first: 'Lagets skott på mål', second: 'lagets hörnor', kind: 'together', given: 56, otherwise: 36, factor: 1.25 },
  { first: 'Matchens fouls', second: 'matchens gula kort', kind: 'together', given: 63, otherwise: 38, factor: 1.25 },
  { first: 'Lagets gula kort', second: 'motståndarens gula kort', kind: 'together', given: 55, otherwise: 41, factor: 1.17 },
  { first: 'Lagets skott', second: 'laget vinner', kind: 'together', given: 42, otherwise: 34, factor: 1.11 },
  { first: 'Lagets skott', second: 'motståndarens skott', kind: 'against', given: 38, otherwise: 57, factor: 0.79 },
  { first: 'Lagets hörnor', second: 'motståndarens hörnor', kind: 'against', given: 38, otherwise: 51, factor: 0.81 },
  { first: 'Lagets hörnor', second: 'lagets mål', kind: 'apart', given: 42, otherwise: 44, factor: 0.96 },
  { first: 'Lagets hörnor', second: 'laget vinner', kind: 'apart', given: 37, otherwise: 38, factor: 0.98 },
  { first: 'Matchens gula kort', second: 'över 2,5 mål', kind: 'apart', given: 56, otherwise: 57, factor: 0.99 },
  { first: 'Matchens skott', second: 'matchens gula kort', kind: 'apart', given: 50, otherwise: 51, factor: 0.99 },
  { first: 'Matchens hörnor', second: 'matchens gula kort', kind: 'apart', given: 49, otherwise: 52, factor: 0.97 },
  { first: 'Lagets offside', second: 'lagets skott', kind: 'apart', given: 47, otherwise: 48, factor: 0.98 },
];

/** Fair odds for both bets when each of them alone has the fair odds 2.00. Without a connection it is 4. */
export const fairTogether = (pair: BetPair) => (pair.kind === 'apart' ? 4 : 4 / pair.factor);

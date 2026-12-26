/** Counts for both teams together. `normal` is what the two teams usually have in that half, from their other matches. */
export interface HalfGroup { first: number; firstNormal: number; second: number; secondNormal: number; }
export interface HalfCarry { name: string; follows: 'yes' | 'unsure' | 'no'; ofTen: number; most: HalfGroup; fewest: HalfGroup; }

/**
 * What an unusual first half says about the second. Measured 2026-12-26 with scripts/offline_v2/measure_half_carry.py on 1,789 matches in nine
 * leagues (fouls 1,777). `ofTen`: of ten more than normal before the break, how many more than normal came after it. `most` and `fewest` are the fifth
 * of the matches with most and with fewest before the break. `unsure`: corners had z 2.3 where 3 was needed.
 */
export const HALF_CARRY: HalfCarry[] = [
  { name: 'Skott', follows: 'yes', ofTen: 1.6, most: { first: 18.4, firstNormal: 12.8, second: 16.3, secondNormal: 15.3 }, fewest: { first: 7.5, firstNormal: 12.8, second: 14.5, secondNormal: 15.2 } },
  { name: 'Skott på mål', follows: 'yes', ofTen: 0.8, most: { first: 7.4, firstNormal: 4.2, second: 5.5, secondNormal: 5.2 }, fewest: { first: 1.5, firstNormal: 4.2, second: 5.0, secondNormal: 5.1 } },
  { name: 'Hörnor', follows: 'unsure', ofTen: 0.6, most: { first: 8.3, firstNormal: 4.7, second: 5.5, secondNormal: 5.4 }, fewest: { first: 1.7, firstNormal: 4.7, second: 5.1, secondNormal: 5.4 } },
  { name: 'Gula kort', follows: 'no', ofTen: 0, most: { first: 3.1, firstNormal: 1.3, second: 2.6, secondNormal: 2.7 }, fewest: { first: 0, firstNormal: 1.4, second: 2.7, secondNormal: 2.8 } },
  { name: 'Fouls', follows: 'yes', ofTen: 1.8, most: { first: 16.1, firstNormal: 11.2, second: 13.7, secondNormal: 12.6 }, fewest: { first: 6.8, firstNormal: 11.2, second: 11.7, secondNormal: 12.3 } },
  { name: 'Inkast', follows: 'yes', ofTen: 1.6, most: { first: 26.0, firstNormal: 18.9, second: 19.9, secondNormal: 18.9 }, fewest: { first: 12.3, firstNormal: 18.9, second: 17.5, secondNormal: 18.6 } },
  { name: 'Inspark', follows: 'yes', ofTen: 1.6, most: { first: 11.1, firstNormal: 7.3, second: 8.9, secondNormal: 8.3 }, fewest: { first: 3.9, firstNormal: 7.3, second: 7.6, secondNormal: 8.3 } },
  { name: 'Tacklingar', follows: 'yes', ofTen: 1.1, most: { first: 21.9, firstNormal: 15.3, second: 17.2, secondNormal: 16.8 }, fewest: { first: 9.3, firstNormal: 15.3, second: 15.5, secondNormal: 16.4 } },
  { name: 'Offside', follows: 'yes', ofTen: 1.0, most: { first: 4.0, firstNormal: 1.8, second: 2.1, secondNormal: 1.8 }, fewest: { first: 0.1, firstNormal: 1.8, second: 1.6, secondNormal: 1.7 } },
];

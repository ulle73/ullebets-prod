import { describe, expect, it } from 'vitest';
import { cornerRows, fitCorners, halfOf, type CornerBets, type CornerKind } from './corner-bets';
import { chanceOf } from './goal-bets';

const none = { most: null, totals: [], home: [], away: [] };
const bets: CornerBets = {
  home: 'Alfa', away: 'Beta', fetchedAt: null, handicap: [[-2, 2.5, 7, 1.8]],
  whole: { most: [1.7, 8, 2.6], totals: [[9.5, 1.85, 1.87], [11.5, 3.1, 1.33]], home: [[5.5, 1.95, 1.77], [6.5, 2.8, 1.4]], away: [[4.5, 2, 1.72]] },
  first: { ...none, most: [2, 5.5, 2.7], totals: [[4.5, 1.9, 1.8]] }, second: { ...none, totals: [[5.5, 2.1, 1.65]], away: [[1.5, 1.4, 2.7]] },
};

describe('corner bets', () => {
  const grid = fitCorners(bets)!;
  const rows = (kind: CornerKind) => cornerRows(bets, grid, kind);
  it('gives the same chances as the tested script', () => {
    const wanted: [CornerKind, string, number][] = [['total', 'Över 11,5 hörnor', 0.28737], ['team', 'Över 6,5 hörnor', 0.31253], ['most', 'Alfa får flest', 0.55417], ['most', 'Lika många', 0.09957],
      ['handicap', 'Alfa −2', 0.35139], ['handicap', 'Lika många', 0.09959], ['first', 'Över 4,5 hörnor', 0.47923], ['first', 'Beta får flest', 0.33616], ['second', 'Över 5,5 hörnor', 0.41245], ['second', 'Över 1,5 hörnor', 0.64029]];
    for (const [kind, name, chance] of wanted) expect(rows(kind).find((row) => row.name === name)!.chance, `${kind} ${name}`).toBeCloseTo(chance, 4);
  });
  it('agrees with the lines it came from, and every set of outcomes adds up', () => {
    expect(chanceOf(grid, (h, a) => h + a > 9.5)).toBeCloseTo(1 / 1.85 / (1 / 1.85 + 1 / 1.87), 3);
    for (const all of [grid, halfOf(grid, 'first'), halfOf(grid, 'second')]) expect(chanceOf(all, () => true)).toBeCloseTo(1, 9);
    expect(rows('handicap').map((row) => [row.name, row.group, row.odds])).toEqual([['Alfa −2', undefined, 2.5], ['Lika många', 'med Alfa −2', 7], ['Beta +2', undefined, 1.8]]);
    expect(rows('handicap').reduce((sum, row) => sum + row.chance, 0)).toBeCloseTo(1, 9);
  });
  it('lists only what Unibet offers, and nothing without a line for each team', () => {
    expect(rows('second').map((row) => [row.name, row.group])).toEqual([['Över 5,5 hörnor', undefined], ['Under 5,5 hörnor', undefined], ['Över 1,5 hörnor', 'Beta'], ['Under 1,5 hörnor', 'Beta']]);
    expect(fitCorners({ ...bets, whole: { ...bets.whole, away: [] } })).toBeNull();
  });
});

import { describe, expect, it } from 'vitest';
import { chanceOf, fitRates, fitScores, goalRows, halfGrid, halfRows, keeps, type GoalBets, type HalfBets } from './goal-bets';

const bets: GoalBets = {
  home: 'Alfa', away: 'Beta', fetchedAt: null, three: [1.98, 3.4, 3.5], both: [1.67, 2.06], double: null,
  totals: [[1.5, 1.23, 3.65], [2.5, 1.8, 1.89]], homeGoals: [[1.5, 1.92, 1.77]], awayGoals: [], handicap: [[-1, 3.5, 3.6, 1.76]], scores: [[3, 3, 30], [1, 0, 6.75], [1, 1, 6.5]],
};

describe('goal bets', () => {
  const grid = fitScores(bets)!;
  it('gives the same chances as the tested script', () => {
    for (const [got, wanted] of [[grid[1]![0]!, 0.0932], [grid[1]![1]!, 0.1292], [grid[0]![0]!, 0.0764], [chanceOf(grid, (h, a) => h > 0 && a > 0), 0.5514], [chanceOf(grid, (h, a) => h - 1 > a), 0.2456]] as const) expect(got).toBeCloseTo(wanted, 3);
  });
  it('agrees with the odds it came from and lists the likeliest score first', () => {
    expect(chanceOf(grid, (h, a) => h > a)).toBeCloseTo(1 / 1.98 / (1 / 1.98 + 1 / 3.4 + 1 / 3.5), 5);
    expect(goalRows(bets, grid, 'scores').at(-1)!.name).toBe('3–3');
    const three = goalRows(bets, grid, 'handicap');
    expect(three.reduce((sum, row) => sum + row.chance, 0)).toBeCloseTo(1, 6);
    expect(three.map((row) => [row.name, row.group])).toEqual([['Alfa −1', undefined], ['Oavgjort', 'med Alfa −1'], ['Beta +1', undefined]]);
  });
  it('splits the goals in halves with the same chances as the tested script', () => {
    const halves: HalfBets = { firstResult: [2.6, 2.1, 4.1], secondResult: null, firstGoal: [1.8, 13, 2.2], bothHalves: [1.7, 2], firstBoth: null, secondBoth: null, homeHalf: null, awayHalf: [2.3, 1.55],
      breakAndEnd: [3, 15, 30, 4.6, 5.4, 7, 25, 15, 6], firstTotals: [], secondTotals: [[1.5, 2, 1.75]], firstHomeGoals: [], secondHomeGoals: [], firstAwayGoals: [], secondAwayGoals: [] };
    const rates = fitRates(bets)!;
    const all = (['first', 'second', 'break'] as const).flatMap((kind) => halfRows({ ...bets, halves }, rates, kind));
    const chance = (name: string) => all.find((row) => row.name === name)!.chance;
    for (const [name, wanted] of [['Alfa vinner halvleken', 0.3496], ['Oavgjort / Alfa', 0.1592], ['Mål i båda halvlekarna: ja', 0.5505], ['Beta vinner minst en halvlek: ja', 0.4152], ['Över 1,5 mål', 0.4586], ['Alfa gör första målet', 0.5371], ['Inget mål i matchen', 0.0764]] as const) expect(chance(name)).toBeCloseTo(wanted, 3);
    expect(halfGrid(rates).reduce((sum, [, value]) => sum + value, 0)).toBeCloseTo(1, 9);
    const break9 = all.filter((row) => row.group === 'paus / slut');
    expect(break9.reduce((sum, row) => sum + row.chance, 0)).toBeCloseTo(1, 9);
    expect(break9.map((row) => row.odds)).toContain(30);
    expect(break9.find((row) => row.name === 'Beta / Alfa')!.odds).toBe(25);
    expect(halfRows(bets, rates, 'first')).toEqual([]);
  });
  it('never shows a fee below zero, and none without odds', () => {
    expect(keeps({ name: '', chance: 0.6, odds: 2 })).toBe(0);
    expect(keeps({ name: '', chance: 0.1, odds: 7 })).toBe(30);
    expect(keeps({ name: '', chance: 0.1, odds: null })).toBeNull();
  });
  it('gives nothing without a line on total goals', () => { expect(fitScores({ ...bets, totals: [] })).toBeNull(); });
});

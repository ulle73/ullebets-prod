import { describe, expect, it } from 'vitest';
import { bestBets, nearest, offered, payingMost, type BacktestLine, type BacktestPart } from './backtest';
import { earlierGroups, hitsOf, type EarlierMatch } from './prices';

const line = (value: number, chance: number | null, bet365?: [number | null, number | null], unibet?: [number | null, number | null]): BacktestLine => ({
  line: value, chance, ...(bet365 && { bet365: { over: bet365[0], under: bet365[1] } }), ...(unibet && { unibet: { over: unibet[0], under: unibet[1] } }) });
const part = (changes: Partial<BacktestPart>): BacktestPart => ({ statKey: 'cornerKicks', period: 'ALL', scope: 'total', model: 'corners_blend_v1', expected: 10, least: 0.02, bet365At: null, lines: [], ...changes });

describe('backtest lines', () => {
  it('uses the same chance at both bookmakers, so the higher odds always have the higher value', () => {
    const row = line(9.5, 0.55, [1.9, 1.9], [1.95, 1.8]);
    expect(offered(part({}), row, 'over', 'bet365')!.ev).toBeCloseTo(0.045);
    expect(offered(part({}), row, 'over', 'unibet')!.ev).toBeCloseTo(0.0725);
    expect(offered(part({}), row, 'under', 'bet365')!.ev).toBeCloseTo(-0.145);
    expect([payingMost(row, 'over'), payingMost(row, 'under')]).toEqual(['unibet', 'bet365']);
    expect(offered(part({}), line(9.5, null, [1.9, 1.9]), 'over', 'bet365')!.ev).toBeNull();
    expect(offered(part({}), line(9.5, 0.5, [1.9, null]), 'under', 'bet365')).toBeNull();
  });

  it('marks no bookmaker when only one sells the line or both pay the same', () => {
    expect(payingMost(line(9.5, 0.5, [1.9, 1.9]), 'over')).toBeNull();
    expect(payingMost(line(9.5, 0.5, [1.9, 1.9], [1.9, null]), 'over')).toBeNull();
    expect(payingMost(line(9.5, 0.5, [1.9, 1.9], [1.8, null]), 'under')).toBeNull();
  });

  it('picks the lines nearest even odds and keeps them in order', () => {
    const rows = [line(7.5, null, [1.2, 4.3]), line(8.5, null, [1.5, 2.5]), line(9.5, null, [1.9, 1.9]), line(10.5, null, undefined, [2.4, null]), line(12.5, null, [5, 1.15])];
    expect(nearest(rows, 3).map((row) => row.line)).toEqual([8.5, 9.5, 10.5]);
  });

  it('takes one bet a market, at the best price, and only what the model itself would play', () => {
    const corners = part({ lines: [line(9.5, 0.55, [1.9, 1.8], [1.95, null]), line(10.5, 0.45, [2.3, 1.6]), line(13.5, 0.3, [6, 1.1])] });
    expect(bestBets([corners]).map((bet) => [bet.line.line, bet.side, bet.book])).toEqual([[9.5, 'over', 'unibet']]);
    expect(bestBets([part({ lines: [line(9.5, 0.53, [1.9, 1.8])] })])).toEqual([]); // less value than the rule asks for
    expect(bestBets([part({ least: null, lines: corners.lines })])).toEqual([]); // not tried against odds
    const shots = (book: 'bet365' | 'unibet') => part({ statKey: 'totalShots', model: 'average_218', least: 0, lines: [line(24.5, 0.4, ...(book === 'bet365' ? [[2, 1.9]] : [undefined, [2, 1.9]]) as [[number, number]])] });
    expect(bestBets([shots('bet365')]).map((bet) => bet.side)).toEqual(['under']);
    expect(bestBets([shots('unibet')])).toEqual([]); // 218 is proven on over only at Unibet
  });
});

const game = (id: string, venue: 'home' | 'away', own: number, other: number | null): EarlierMatch => ({ id, venue, date: '2026-12-01', at: 1_796_000_000 + Number(id), opponent: `Lag ${id}`, counts: { cornerKicks: { ALL: [own, other] } } });
// The two teams met in match 3, which counts once when both teams are counted.
const earlier = { home: [game('1', 'home', 9, 2), game('2', 'away', 3, 4), game('3', 'home', 6, 7), game('5', 'home', 4, null)], away: [game('3', 'away', 7, 6), game('4', 'away', 1, 5), game('6', 'home', 8, 8)] };
const short = (scope: string, limit?: number) => earlierGroups(earlier, 'cornerKicks', 'ALL', scope, limit).map((group) => [group.team, group.whose, group.rows.map((row) => `${row.id}:${row.value}`).join(' ')]);

describe('earlier matches', () => {
  it('counts both teams together at their own venue', () => {
    expect(short('total')).toEqual([['home', 'both', '3:13 1:11'], ['away', 'both', '4:6']]);
  });

  it('counts a team at its venue and what the other lets its opponents have there', () => {
    expect(short('home')).toEqual([['home', 'own', '5:4 3:6 1:9'], ['away', 'against', '4:5']]);
    expect(short('away')).toEqual([['away', 'own', '4:1 3:7'], ['home', 'against', '1:2']]);
  });

  it('keeps only the latest and says nothing about what was never counted', () => {
    expect(short('home', 1)).toEqual([['home', 'own', '5:4'], ['away', 'against', '4:5']]);
    expect(earlierGroups(earlier, 'cornerKicks', '1ST', 'home')).toEqual([]);
    expect(earlierGroups(undefined, 'cornerKicks', 'ALL', 'home')).toEqual([]);
  });

  it('wins neither side on exactly the line', () => {
    const rows = [{ value: 8 }, { value: 9 }, { value: 10 }];
    expect([hitsOf(rows, 9, 'over'), hitsOf(rows, 9, 'under'), hitsOf(rows, 8.5, 'over')]).toEqual([1, 1, 2]);
  });
});

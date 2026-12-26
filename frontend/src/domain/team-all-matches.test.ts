import { describe, expect, it } from 'vitest';
import type { RichTeamProfileContext } from './drilldown-types';
import { allMatchesContext, buildTeamStatChartRows, pastGames } from './team-stats';

const context = (value: number, leagueAverage: number, dates: string[]) => ({
  games: dates.map((date) => ({ date })), statistics: {},
  comparison: { for: { totalShots: { ALL: { value, leagueAverage, rank: 4 } } }, against: {} },
}) as unknown as RichTeamProfileContext;

describe('all matches of a team', () => {
  it('is the mean of the venues, with the matches in order', () => {
    const contexts = { home: context(15, 14, ['2026-12-20', '2026-12-01']), away: context(12, 11, ['2026-12-13']) };
    const all = allMatchesContext(contexts)!;
    expect(pastGames(contexts, 'all').map((game) => [game.date, game.atHome])).toEqual([['2026-12-20', true], ['2026-12-13', false], ['2026-12-01', true]]);
    expect(pastGames(contexts, 'away').map((game) => game.date)).toEqual(['2026-12-13']);
    const row = buildTeamStatChartRows(all, 'all', 'for').find((item) => item.rowKey === 'totalShots:ALL')!;
    expect([row.value, row.leagueAverage]).toEqual([13.5, 12.5]);
    expect(row.deviationPct).toBeCloseTo(8);
  });

  it('waits until the profiles have it for both venues', () => {
    expect(allMatchesContext({ home: context(15, 14, []), away: { ...context(12, 11, []), comparison: null } })).toBeNull();
    expect(allMatchesContext({ home: context(15, 14, []), away: null })).toBeNull();
  });
});

import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { addRecords } from '../components/StartResults';
import type { ClosingRecord, ClosingTip, CountBet, CountBetsResponse } from '../domain/count-bets';
import type { ScheduledMatch } from '../domain/types';
import { BELIEFS } from '../domain/beliefs';
import { bestBets, nextMatches } from '../pages/StartPage';
import { renderApp } from '../test/render-app';

const HOUR = 3_600_000;
const soon = new Date(Date.now() + 30 * HOUR).toISOString();
const summary = { closed: 0, beatClose: 0, closeGain: null, bets: 0, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const teams = { matchKey: 'sofascore:1', homeTeamKey: 'l:1', awayTeamKey: 'l:2', homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: soon };
const bet: CountBet = {
  ...teams, id: 'a', model: 'average_218', stat: 'shotsOnGoal', stage: '1d', window: '1d', scope: 'home', side: 'over', line: 5.5, odds: 1.63, probability: 0.64, ev: 0.042, safeEv: 0.007,
  expected: 6.6, marketExpected: 6, placedAt: new Date().toISOString(), minutesBefore: 1800, status: 'open', actual: null, profit: null, closingOdds: null,
};
const tip: ClosingTip = { ...teams, id: 't', stat: 'cornerKicks', scope: 'all', side: 'under', line: 9.5, odds: 1.9, move: -0.02, minutesBefore: 1800, status: 'open', closingOdds: null, profit: null };
const record = (change: Partial<ClosingRecord>) => ({ stat: 'totalShots' as const, tips: 0, pending: 0, beat: 0, same: 0, worse: 0, missing: 0, gain: null, roi: null, ...change });
const stats: CountBetsResponse['closing']['stats'] = [{ ...record({}) }, { ...record({ beat: 1, worse: 1, gain: -0.01 }), stat: 'shotsOnGoal' }, { ...record({ beat: 5, same: 1, gain: 0.03 }), stat: 'cornerKicks' }];
const body = (change: Partial<CountBetsResponse> = {}): CountBetsResponse => ({
  generatedAt: new Date().toISOString(), model: null, closing: { stats: stats.map((row) => ({ ...record({}), stat: row.stat })), tips: [] },
  comparison: { matches: 0, prices: 0, models: [] }, summary, counts: { pending: 0, settled: 0 }, curve: [], cells: [], bets: [], hasMore: false, ...change,
});
const match: ScheduledMatch = {
  ...teams, sourceMatchId: 1, sourceDate: soon.slice(0, 10), leagueKey: 'pl', statusType: 'notstarted', state: 'upcoming', homeScore: null, awayScore: null, resultFetchedAt: null, bets: 4,
};

describe('start page', () => {
  it('shows matches first, then the best bets and the odds expected to fall', async () => {
    renderApp('/', { '/api/v1/bets': body({ bets: [bet], closing: { stats, tips: [tip] } }), '/api/v1/schedule': { matches: [match] } });
    const best = within(await screen.findByRole('region', { name: 'Bästa spelen' }));
    for (const text of ['Över 5,5 skott på mål', '6,6', '+4,2 %', 'Säkrare']) expect(best.getByText(text)).toBeInTheDocument();
    // One over the chance: the odds where the bet breaks even at any bookmaker.
    expect(best.getByText(/minst 1,56 i odds/)).toBeInTheDocument();
    const falling = within(screen.getByRole('region', { name: 'Odds som väntas sjunka' }));
    expect(falling.getByText('Under 9,5 hörnor')).toBeInTheDocument();
    expect(falling.queryByText('Vår EV')).not.toBeInTheDocument();
    expect(await screen.findByRole('link', { name: /Arsenal.*Chelsea.*1 spel/ })).toHaveAttribute('href', '/matcher/match-1');
    expect(screen.getAllByRole('region').map((region) => region.getAttribute('aria-label')))
      .toEqual(['Matcher', 'Bästa spelen', 'Odds som väntas sjunka', 'Stämmer det?', 'Så har det gått för bästa spelen', 'Så har det gått för CLV-modellen']);
  });

  it.each([[1.7, /^Oddset var 1,70 lör.* 26 dec.* 10:12, vår EV är då \+8,8.%\.$/], [1.5, /^Oddset var 1,50 lör.* 26 dec.* 10:12\. Då är spelet inte plus längre\.$/], [1.63, /^Oddset hämtades lör.* 26 dec.* 10:12\.$/]])('says when the newest odds, %s, were fetched', async (newest, text) => {
    renderApp('/', {
      '/api/v1/bets': body({ bets: [bet] }), '/api/v1/schedule': { matches: [match] },
      '/api/v1/prices/sofascore%3A1': { matchKey: 'sofascore:1', eventUrl: null, earlier: { home: [], away: [] }, lines: { 'sofascore:1|shotsOnGoal|home|ALL|5.5': { history: [['2026-12-25T09:12:00Z', 1.63, null], ['2026-12-26T09:12:00Z', newest, null]], links: {} } } },
    });
    expect(await screen.findByText(text)).toBeInTheDocument();
  });

  it('says that a match has begun', async () => {
    renderApp('/', { '/api/v1/bets': body(), '/api/v1/schedule': { matches: [{ ...match, startTime: new Date(Date.now() - 1000).toISOString() }] } });
    expect(await screen.findByRole('link', { name: /Arsenal.*Chelsea/ })).toHaveTextContent('Pågår');
  });

  it('counts how many tips beat the last odds and by how much on average', async () => {
    renderApp('/', { '/api/v1/bets': body({ closing: { stats, tips: [] } }) });
    const results = within(await screen.findByRole('region', { name: 'Så har det gått för CLV-modellen' }));
    for (const text of ['6 av 8', '+2,0 %']) expect(results.getAllByText(text)).toHaveLength(2);
    expect(results.getByRole('row', { name: /Hörnor.*83 %.*5 av 6.*\+3,0 %.*68 %/ })).toBeInTheDocument();
  });

  it('says plainly that there is nothing yet', async () => {
    renderApp('/', { '/api/v1/bets': body(), '/api/v1/schedule': { matches: [] } });
    expect(await screen.findByText(/Inga spel just nu/)).toBeInTheDocument();
    expect(document.title).toBe('Start · Ullebets');
    for (const text of [/Inga tips just nu/, '0 rättade', /Inget tips är jämfört/]) expect(screen.getByText(text)).toBeInTheDocument();
  });

  it('shows one claim of the day and leads to the statistics, also while the bets are missing', async () => {
    renderApp('/', { '/api/v1/schedule': { matches: [] } });
    const fact = within(await screen.findByRole('region', { name: 'Stämmer det?' }));
    expect(BELIEFS.map((belief) => belief.claim)).toContain(fact.getByRole('heading', { level: 3 }).textContent);
    expect(fact.getByText(/^Stämmer( inte)?\.$|^Delvis\.$|^Går inte att säga\.$/)).toBeInTheDocument();
    expect(fact.getByRole('link', { name: `Alla ${BELIEFS.length} påståenden` })).toHaveAttribute('href', '/statistik?visa=myter');
  });

  it('keeps the newest bet per match and statistic, best first', () => {
    const newer = { ...bet, id: 'b', minutesBefore: 100, ev: 0.02 };
    const other = { ...bet, id: 'c', stat: 'totalShots' as const, ev: 0.03 };
    expect(bestBets([bet, newer, other, { ...other, id: 'd', matchKey: 'x', status: 'won' }]).map((row) => row.id)).toEqual(['c', 'b']);
  });

  it('shows the next day with matches when today has none', () => {
    const now = new Date('2026-12-27T21:00:00Z');
    const at = (id: string, startTime: string) => ({ ...match, matchKey: id, startTime });
    const [old, later] = [at('old', '2026-12-24T15:00:00Z'), at('later', '2026-12-29T15:00:00Z')];
    expect(nextMatches([old, later], now)?.[1]).toEqual([later]);
    expect(nextMatches([old, at('today', '2026-12-27T15:00:00Z'), later], now)?.[1].map((row) => row.matchKey)).toEqual(['today']);
    expect(nextMatches([old], now)).toBeUndefined();
  });

  it('weighs every compared tip the same', () => {
    expect(addRecords([record({ beat: 3, worse: 1, gain: 0.04 }), record({ worse: 4, gain: -0.02 }), record({})])).toEqual({ beat: 3, total: 8, gain: expect.closeTo(0.01, 9) as number });
    expect(addRecords([record({})])).toEqual({ beat: 0, total: 0, gain: null });
  });
});

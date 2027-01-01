import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { addRecords } from '../components/StartResults';
import type { ClosingRecord, ClosingTip, CountBetsResponse } from '../domain/count-bets';
import type { ScheduledMatch } from '../domain/types';
import { BELIEFS } from '../domain/beliefs';
import { nextMatches } from '../pages/StartPage';
import { dailyAnswer, dailyBet } from '../test/daily';
import { renderApp } from '../test/render-app';

const HOUR = 3_600_000;
const soon = new Date(Date.now() + 30 * HOUR).toISOString();
const summary = { closed: 0, beatClose: 0, closeGain: null, bets: 0, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const teams = { matchKey: 'sofascore:1', homeTeamKey: 'l:1', awayTeamKey: 'l:2', homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: soon };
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
  it('shows matches first, then Dagens spel and the odds expected to fall', async () => {
    renderApp('/', { '/api/v1/bets/daily': dailyAnswer({ bets: [dailyBet({ startTime: soon })] }), '/api/v1/bets': body({ closing: { stats, tips: [tip] } }), '/api/v1/schedule': { matches: [match] } });
    const best = within(await screen.findByRole('region', { name: 'Dagens spel' }));
    for (const text of ['Över 12,5 skott av Arsenal', 'bet365', '13,4', '+7,6 %']) expect(best.getByText(text)).toBeInTheDocument();
    expect(best.getByRole('link', { name: 'Hela listan' })).toHaveAttribute('href', '/spel?visa=dagens');
    const falling = within(await screen.findByRole('region', { name: 'Odds som väntas sjunka' }));
    expect(falling.getByText('Under 9,5 hörnor')).toBeInTheDocument();
    expect(await screen.findByRole('link', { name: /Arsenal.*Chelsea.*1 spel/ })).toHaveAttribute('href', '/matcher/match-1');
    expect(screen.getAllByRole('region').map((region) => region.getAttribute('aria-label')))
      .toEqual(['Matcher', 'Dagens spel', 'Odds som väntas sjunka', 'Stämmer det?', 'Så har det gått för modell 218', 'Så har det gått för CLV-modellen']);
  });

  it('keeps the older results in sight, and adds those of the list when it has some', async () => {
    const old = body({ summary: { ...summary, bets: 82, settled: 30, won: 15, roi: 0.162, profit: 4.85 } });
    const bet365 = body({ summary: { ...summary, bets: 98, settled: 37, won: 17, roi: -0.154, profit: -5.7 } });
    const { unmount } = renderApp('/', { '/api/v1/bets/daily': dailyAnswer(), '/api/v1/bets/bet365': bet365, '/api/v1/bets': old, '/api/v1/schedule': { matches: [] } });
    const older = within(await screen.findByRole('region', { name: 'Så har det gått för modell 218' }));
    expect(older.getByRole('row', { name: /^Unibet 82 30 15 / })).toHaveTextContent('+4,85 u (+16,2 %)');
    expect(await older.findByRole('row', { name: /^bet365 98 37 17 / })).toHaveTextContent('−5,70 u (−15,4 %)');
    expect(older.getByRole('link', { name: 'Alla rättade' })).toHaveAttribute('href', '/spel?visa=rattade');
    expect(await older.findByText(/Den nya listan började 1 januari och har inga rättade spel än/)).toBeInTheDocument();
    expect(screen.queryByRole('region', { name: 'Så har det gått för Dagens spel' })).not.toBeInTheDocument();
    unmount();
    renderApp('/', { '/api/v1/bets/daily': dailyAnswer({ summary: { ...summary, bets: 3, settled: 2, won: 1, roi: 0.1, profit: 0.2 } }), '/api/v1/bets': old, '/api/v1/schedule': { matches: [] } });
    expect(within(await screen.findByRole('region', { name: 'Så har det gått för Dagens spel' })).getByText('1 av 2')).toBeInTheDocument();
    expect(within(await screen.findByRole('region', { name: 'Så har det gått för modell 218' })).queryByText(/Den nya listan/)).not.toBeInTheDocument();
  });

  it('shows one day at a time and says how many more there are', async () => {
    const bets = Array.from({ length: 7 }, (_, n) => dailyBet({ id: `${n}`, matchKey: `sofascore:${n}`, line: n + 0.5, startTime: n < 2 ? soon : new Date(Date.parse(soon) + 24 * HOUR).toISOString() }));
    renderApp('/', { '/api/v1/bets/daily': dailyAnswer({ bets }), '/api/v1/schedule': { matches: [] } });
    const best = within(await screen.findByRole('region', { name: 'Dagens spel' }));
    expect(best.getAllByRole('article')).toHaveLength(2);
    expect(best.getByRole('heading', { level: 2 })).toHaveTextContent(/^Nästa spel: /);
    expect(best.getByRole('link', { name: 'Visa 5 till' })).toHaveAttribute('href', '/spel?visa=dagens');
  });

  it('shows the list although the tips of the CLV model are missing, and the other way around', async () => {
    const { unmount } = renderApp('/', { '/api/v1/bets/daily': dailyAnswer({ bets: [dailyBet()] }), '/api/v1/schedule': { matches: [] } });
    expect(await screen.findByRole('region', { name: 'Dagens spel' })).toBeInTheDocument();
    unmount();
    renderApp('/', { '/api/v1/bets': body({ closing: { stats, tips: [tip] } }), '/api/v1/schedule': { matches: [] } });
    expect(await screen.findByText('Under 9,5 hörnor')).toBeInTheDocument();
    expect(await screen.findByText('Spelen kunde inte hämtas')).toBeInTheDocument();
  });

  it.each([[1.7, /^Oddset var 1,70 lör.* 26 dec.* 10:12\.$/], [1.9, /^Oddset hämtades lör.* 26 dec.* 10:12\.$/]])('says when the newest odds on a tip, %s, were fetched', async (newest, text) => {
    renderApp('/', {
      '/api/v1/bets': body({ closing: { stats, tips: [tip] } }), '/api/v1/schedule': { matches: [match] },
      '/api/v1/prices/sofascore%3A1': { matchKey: 'sofascore:1', eventUrl: null, earlier: { home: [], away: [] }, lines: { 'sofascore:1|cornerKicks|total|ALL|9.5': { history: [['2026-12-25T09:12:00Z', null, 1.9], ['2026-12-26T09:12:00Z', null, newest]], links: {} } } },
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
    renderApp('/', { '/api/v1/bets/daily': dailyAnswer(), '/api/v1/bets': body(), '/api/v1/schedule': { matches: [] } });
    expect(await screen.findByText(/Inga spel just nu/)).toBeInTheDocument();
    expect(document.title).toBe('Start · Ullebets');
    for (const text of [/Inga tips just nu/, /har inga rättade spel än/, /Inget tips är jämfört/]) expect(await screen.findByText(text)).toBeInTheDocument();
  });

  it('shows one claim of the day and leads to the statistics, also while the bets are missing', async () => {
    renderApp('/', { '/api/v1/schedule': { matches: [] } });
    const fact = within(await screen.findByRole('region', { name: 'Stämmer det?' }));
    expect(BELIEFS.map((belief) => belief.claim)).toContain(fact.getByRole('heading', { level: 3 }).textContent);
    expect(fact.getByText(/^Stämmer( inte)?\.$|^Delvis\.$|^Går inte att säga\.$/)).toBeInTheDocument();
    expect(fact.getByRole('link', { name: `Alla ${BELIEFS.length} påståenden` })).toHaveAttribute('href', '/statistik?visa=myter');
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

import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { ClosingTip, CountBet, CountBetsResponse } from '../domain/count-bets';
import { renderApp } from '../test/render-app';

const summary = { closed: 0, beatClose: 0, closeGain: null, bets: 1, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const open: CountBet = {
  id: 'a', matchKey: 'm1', homeTeamKey: 'l:1', awayTeamKey: 'l:2', homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: '2026-12-26T20:00:00Z',
  stat: 'totalShots', stage: 'last', window: 'last', scope: 'home', side: 'over', line: 10.5, odds: 1.86, probability: 0.68, ev: 0.273, expected: 11.9, marketExpected: 10.3,
  placedAt: '2026-12-26T19:50:00Z', minutesBefore: 10, status: 'open', preliminary: false, actual: null, profit: null, closingOdds: null,
};
const won: CountBet = { ...open, status: 'won', actual: 14, profit: 0.86 };
const cell = { ...summary, stat: 'totalShots' as const, stage: 'last' as const, weight: 0.47, trainedMatches: 954 };

const noTips = { tips: 0, pending: 0, beat: 0, same: 0, worse: 0, missing: 0, gain: null, roi: null };
const closing: CountBetsResponse['closing'] = { stats: [{ ...noTips, stat: 'totalShots' }, { ...noTips, stat: 'shotsOnGoal' }, { ...noTips, stat: 'cornerKicks' }], tips: [] };

function body(change: Partial<CountBetsResponse>): CountBetsResponse {
  return { generatedAt: '2026-12-26T19:51:00Z', model: { trainedAt: '2026-12-26T02:30:00Z' }, closing, summary, counts: { pending: 1, settled: 0 }, curve: [], cells: [cell], bets: [open], hasMore: false, ...change };
}

const requested = (fetchMock: ReturnType<typeof renderApp>['fetchMock']) => fetchMock.mock.calls.map(([input]) => (typeof input === 'string' ? input : input instanceof URL ? input.href : input.url));

describe('bets page', () => {
  it('opens on the bets and shows that a bet is registered before the match', async () => {
    renderApp('/', { '/api/v1/bets': body({}) });
    const card = await screen.findByRole('article', { name: 'Över 10,5 skott · Arsenal, Arsenal – Chelsea' });
    expect(card).toHaveTextContent(/Spelat .*20:50/);
    for (const text of ['Vi tror', '11,9', 'Unibet tror', '10,3', '+27,3 %', 'Väntar']) expect(within(card).getByText(text)).toBeInTheDocument();
    expect(screen.queryByText(/T-30|closing|scope|V6/i)).not.toBeInTheDocument();
  });

  it('shows the outcome, what we expected and the result after grading', async () => {
    renderApp('/spel?visa=rattade&tid=last', { '/api/v1/bets': body({ bets: [won], counts: { pending: 0, settled: 1 }, summary: { ...summary, settled: 1, won: 1, expectedEv: 0.273, roi: 0.86, profit: 0.86 } }) });
    const card = await screen.findByRole('article', { name: /Över 10,5 skott/ });
    for (const text of ['Vi trodde', 'Unibet trodde', '14 skott', 'Vinst +0,86 u']) expect(within(card).getByText(text)).toBeInTheDocument();
    expect(within(screen.getByRole('table')).getByText('+0,86 u')).toBeInTheDocument();
    expect(within(card).getByRole('img')).toHaveAccessibleName('Gränsen är 10,5. Vi: 11,9. Unibet: 10,3. Utfall: 14.');
    expect(screen.getByText(/för få spel/)).toBeInTheDocument();
  });

  it('shows whether a bet on the first price beat the last one', async () => {
    const bet: CountBet = { ...won, stage: 'first', window: '3d', minutesBefore: 5000, closingOdds: 1.72 };
    renderApp('/spel?visa=rattade', { '/api/v1/bets': body({ bets: [bet], counts: { pending: 0, settled: 1 }, summary: { ...summary, settled: 1, won: 1, closed: 1, beatClose: 1, closeGain: 0.081 } }) });
    expect(await screen.findByText('Vi slog sista oddset: 1,86 mot 1,72.')).toBeInTheDocument();
    expect(screen.getByText('Vårt odds var +8,1 % mot det sista')).toBeInTheDocument();
  });

  it('lists the same match at every time it was played', async () => {
    const early: CountBet = { ...open, id: 'b', stage: 'first', window: '3d', minutesBefore: 4980, line: 9.5, odds: 1.7 };
    renderApp('/spel', { '/api/v1/bets': body({ bets: [early, { ...open, id: 'c', stage: '2h', window: '2h', minutesBefore: 63 }] }) });
    const table = within(await screen.findByRole('table', { name: 'Spel vid varje tid' }));
    expect(table.getByRole('row', { name: /Första oddset.*83 tim före.*Över 9,5.*1,70/ })).toBeInTheDocument();
    expect(table.getByRole('row', { name: /2 timmar före.*63 min före.*Över 10,5.*1,86/ })).toBeInTheDocument();
    // Only the newest bet is shown in full.
    expect(screen.getAllByRole('article')).toHaveLength(1);
  });

  it('can show one time and marks an early last price', async () => {
    const { fetchMock } = renderApp('/spel', { '/api/v1/bets': body({ bets: [{ ...open, minutesBefore: 29, preliminary: true }] }) });
    expect(await screen.findByText('Preliminärt')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Sista oddset/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Hörnor' }));
    await waitFor(() => expect(requested(fetchMock)).toContain('/api/v1/bets?stat=cornerKicks&stage=last&status=pending&limit=50'));
  });

  it('shows how often the closing model beat the closing odds', async () => {
    const tip: ClosingTip = { ...open, id: 'c', stat: 'cornerKicks', scope: 'all', line: 9.5, odds: 1.9, closingOdds: 1.8, minutesBefore: 4980, profit: 0.9, status: 'beat' };
    const stats = closing.stats.map((row) => (row.stat === 'cornerKicks' ? { ...row, tips: 5, beat: 3, same: 1, worse: 1, gain: 0.02 } : row));
    renderApp('/spel', { '/api/v1/bets': body({ closing: { stats, tips: [tip, { ...tip, id: 'd', closingOdds: null, profit: null, status: 'open' }] } }) });
    fireEvent.click(await screen.findByRole('button', { name: 'Mot stängningsoddset' }));
    const corners = within(await screen.findByRole('region', { name: 'Hörnor mot stängningsoddset' }));
    for (const text of ['60 %', '3 av 5 tips slog stängningsoddset', 'För få tips för att dra slutsatser.', '68 %', '102 av 151 tips slog stängningsoddset']) expect(corners.getByText(text)).toBeInTheDocument();
    const table = within(screen.getByRole('table', { name: 'Tips mot stängningsoddset' }));
    expect(table.getByRole('row', { name: /Över 9,5 hörnor.*1,90.*1,80.*\+5,6 %.*Slog/ })).toBeInTheDocument();
    expect(table.getByRole('row', { name: /Väntar/ })).toBeInTheDocument();
    expect(screen.queryByRole('group', { name: 'När vi spelade' })).not.toBeInTheDocument();
  });

  it('explains an empty list and a failed request in plain words', async () => {
    renderApp('/spel', { '/api/v1/bets': body({ bets: [], counts: { pending: 0, settled: 0 } }) });
    expect(await screen.findByText('Inga kommande spel just nu')).toBeInTheDocument();
  });

  it('shows a failure instead of an empty list', async () => {
    renderApp('/spel');
    expect(await screen.findByText('Spelen kunde inte hämtas')).toBeInTheDocument();
  });

  it('summarises every kind of bet on the model page', async () => {
    renderApp('/modell', { '/api/v1/bets': body({}) });
    const table = within(await screen.findByRole('region', { name: 'Skott' }));
    expect(table.getByRole('row', { name: /Sista oddset/ })).toHaveTextContent('0 av 300');
    expect(screen.getByRole('region', { name: 'Skott mot stängningsoddset' })).toHaveTextContent('Inga jämförda tips än.');
    expect(table.getByText(/Litar på vår statistik/)).toHaveTextContent('47 % vid sista oddset');
  });
});

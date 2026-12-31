import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { graded, upcoming, type Bet365Response, type CountBet, type CountBetsResponse } from '../domain/count-bets';
import { openFilters } from '../test/bet-toolbar';
import { renderApp } from '../test/render-app';

const summary = { closed: 0, beatClose: 0, closeGain: null, bets: 1, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const bet: CountBet = {
  id: 'u', model: 'average_218', matchKey: 'm1', homeTeamKey: 'l:1', awayTeamKey: 'l:2', homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: '2026-12-30T20:00:00Z',
  stat: 'totalShots', stage: '1d', window: '1d', scope: 'home', side: 'over', line: 10.5, odds: 1.86, probability: 0.6, ev: 0.1, expected: 11.9, marketExpected: 10.3,
  placedAt: '2026-12-29T19:50:00Z', minutesBefore: 1440, status: 'open', actual: null, profit: null, closingOdds: null,
};
const under: CountBet = { ...bet, id: 'b', book: 'bet365', side: 'under', scope: 'away', line: 12.5, odds: 1.83, marketExpected: 12.9 };
const none = { tips: 0, pending: 0, beat: 0, same: 0, worse: 0, missing: 0, gain: null, roi: null };
const unibet = (bets: CountBet[], more: Partial<CountBetsResponse> = {}): CountBetsResponse => ({
  generatedAt: '2026-12-29T20:00:00Z', model: null, closing: { stats: (['totalShots', 'shotsOnGoal', 'cornerKicks'] as const).map((stat) => ({ ...none, stat })), tips: [] }, comparison: { matches: 0, prices: 0, models: [] },
  summary, counts: { pending: bets.length, settled: 0 }, curve: [], cells: [], bets, hasMore: false, ...more,
});
const bet365 = (bets: CountBet[], more: Partial<Bet365Response> = {}): Bet365Response => ({
  generatedAt: '2026-12-29T20:00:00Z', summary, sides: { over: summary, under: summary }, counts: { pending: bets.length, settled: 0 }, bets, hasMore: false, ...more,
});
const both = (a: CountBetsResponse, b: Bet365Response) => ({ '/api/v1/bets': a, '/api/v1/bets/bet365': b });

describe('bets at bet365', () => {
  it('stand beside those at Unibet in the same match, each under its own name', async () => {
    renderApp('/spel', both(unibet([bet]), bet365([under, { ...under, id: 'c', matchKey: 'm2', homeTeamName: 'Leeds' }])));
    const right = await screen.findAllByRole('region', { name: 'bet365' });
    const left = screen.getAllByRole('region', { name: 'Unibet' });
    expect([left.length, right.length]).toEqual([2, 2]);
    expect(within(left[0]!).getByText('Unibet tror')).toBeInTheDocument();
    expect(within(right[0]!).getByText('bet365 tror')).toBeInTheDocument();
    expect(within(right[0]!).getByRole('article', { name: /^Under 12,5 skott/ })).toHaveTextContent('1,83');
    // Only Unibet's moves are stored, so bet365's odds are no button.
    expect(within(right[0]!).queryByRole('button', { name: /Visa hur det rört sig/ })).not.toBeInTheDocument();
    expect(within(left[1]!).getByText('Inget spel')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Kommande (3)' })).toBeInTheDocument();
  });

  it('can be shown alone, without the choices that are only about Unibet', async () => {
    renderApp('/spel', both(unibet([bet]), bet365([under])));
    await screen.findByRole('region', { name: 'bet365' });
    const filters = await openFilters();
    expect(filters.getByRole('group', { name: 'När vi spelade' })).toHaveTextContent('Gäller bara Unibet');
    fireEvent.click(within(filters.getByRole('group', { name: 'Spelbolag' })).getByRole('button', { name: 'bet365' }));
    await waitFor(() => expect(screen.getAllByRole('article')).toHaveLength(1));
    expect(filters.getByRole('group', { name: 'Typ av spel' })).toBeInTheDocument();
    expect(screen.queryByRole('group', { name: 'När vi spelade' })).not.toBeInTheDocument();
  });

  it('do not take Unibet down with them when they cannot be read', async () => {
    renderApp('/spel', { '/api/v1/bets': unibet([bet]) });
    expect(await screen.findByRole('article')).toBeInTheDocument();
    expect(await within(screen.getByRole('region', { name: 'bet365' })).findByText('Kunde inte hämtas')).toBeInTheDocument();
  });

  it('say what a moved line was worth on ours, and that it is worked out', async () => {
    const moved: CountBet = { ...under, status: 'won', actual: 10, profit: 0.83, closingMoved: { line: 11.5, odds: 1.52 } };
    renderApp('/spel?visa=rattade', both(unibet([]), bet365([moved], { counts: { pending: 0, settled: 1 } })));
    expect((await screen.findByText('+20,4 % omräknat')).parentElement).toHaveTextContent('1,52 +20,4 % omräknat');
  });

  it('have results of their own, over and under apart', async () => {
    const done: CountBet = { ...under, status: 'won', actual: 10, profit: 0.83 };
    const total = { ...summary, settled: 1, won: 1, profit: 0.83, roi: 0.83 };
    renderApp('/spel?visa=rattade', both(unibet([]), bet365([done], { summary: total, sides: { over: { ...summary, profit: null }, under: total }, counts: { pending: 0, settled: 1 } })));
    const table = await screen.findByRole('table');
    expect(within(screen.getByRole('region', { name: 'Resultat hos bet365' })).getByText('Över: 0 av 0 vunna, — · Under: 1 av 1 vunna, +0,83 u')).toBeInTheDocument();
    expect(within(table).getByRole('row', { name: /Under 12,5 skott/ })).toHaveTextContent('bet365');
  });

  it('are graded in one list with those at Unibet, the newest first and the oldest on request', async () => {
    const won = (id: string, day: number, more: Partial<CountBet> = {}): CountBet => ({ ...bet, id, matchKey: id, homeTeamName: id, startTime: `2026-12-${day}T20:00:00Z`, status: 'won', actual: 12, profit: 0.86, ...more });
    const ours = Array.from({ length: 15 }, (_, i) => won(`u${i}`, 28 - i));
    renderApp('/spel?visa=rattade', both(unibet(ours, { counts: { pending: 0, settled: 15 } }), bet365([won('newest', 29, { book: 'bet365' })], { counts: { pending: 0, settled: 1 } })));
    const table = await screen.findByRole('table');
    await waitFor(() => expect(within(table).getAllByRole('row')[1]).toHaveTextContent(/newest.*bet365/));
    expect(within(table).getAllByRole('row')[2]).toHaveTextContent(/u0.*Unibet/);
    expect(within(table).getAllByRole('row')).toHaveLength(16);
    fireEvent.click(screen.getByRole('button', { name: 'Visa alla 16' }));
    expect(within(table).getAllByRole('row')).toHaveLength(17);
    expect(screen.queryByRole('button', { name: /^Visa (alla|fler)/ })).not.toBeInTheDocument();
  });

  it('end where the shorter list was cut, so that no column looks empty by mistake', () => {
    const later = { ...under, matchKey: 'm9', startTime: '2026-12-31T20:00:00Z' };
    expect(upcoming([{ bets: [bet], hasMore: true }, { bets: [under, later], hasMore: false }]).map((row) => row.id + row.matchKey)).toEqual(['um1', 'bm1']);
    expect(upcoming([{ bets: [bet], hasMore: false }, { bets: [under, later], hasMore: false }])).toHaveLength(3);
    expect(graded([{ bets: [later], hasMore: true }, { bets: [later, under], hasMore: false }]).map((row) => row.matchKey)).toEqual(['m9', 'm9']);
  });
});

import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { CountSummary, LeaderboardResponse, TipsterBet, TipsterResponse, TipsterTest } from '../domain/count-bets';
import { openFilters, pickView, shownView } from '../test/bet-toolbar';
import { renderApp } from '../test/render-app';

const none: CountSummary = { closed: 0, beatClose: 0, closeGain: null, bets: 0, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const bet: TipsterBet = {
  id: 'tipster_copy_v1:m1:bet365:totalShots:home', matchKey: 'm1', homeTeamKey: null, awayTeamKey: null, homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: '2027-01-02T15:00:00Z',
  stat: 'totalShots', stage: '1d', window: '1d', scope: 'home', side: 'over', line: 14.5, odds: 1.95, probability: 0.61, ev: 0.19, expected: 16.4, marketExpected: 14.4, placedAt: '2027-01-01T18:00:00Z', minutesBefore: 1260,
  status: 'open', actual: null, profit: null, closingOdds: null, book: 'bet365', tests: ['A', 'B'], placedLate: false,
};
const test = (more: Partial<TipsterTest>): TipsterTest => ({ test: 'A', book: 'bet365', stat: 'totalShots', value: 1.1666, needed: 100, summary: none, verdict: { status: 'early', bets: null, roi: null, error: null, next: 100 }, ...more });
const tests = [test({ summary: { ...none, bets: 1 } }), test({ test: 'B', value: 1.09, needed: 200, verdict: { status: 'early', bets: null, roi: null, error: null, next: 200 } }), test({ test: 'C', stat: 'shotsOnGoal' }), test({ test: 'D', stat: 'shotsOnGoal', book: 'unibet' })];
const data = (more: Partial<TipsterResponse> = {}): TipsterResponse => ({
  generatedAt: '2027-01-01T18:05:00Z', begin: '2027-01-01T00:00:00Z', until: '2027-07-01T00:00:00Z', sure: 2.25, summary: { ...none, bets: 1 }, tests, all: none, curve: [], counts: { pending: 1, settled: 0 }, bets: [bet], hasMore: false, ...more,
});
const row = (name: RegExp) => within(screen.getByRole('table', { name: 'Resultat för varje prov' })).getByRole('row', { name });

describe('the copy of a tipster', () => {
  it('shows the bet, its tests and that nothing is proven', async () => {
    renderApp('/spel?visa=tipsterkopian', { '/api/v1/bets/tipster-copy': data() });
    const shown = await screen.findByRole('article', { name: 'Över 14,5 skott, Arsenal' });
    expect(shown).toHaveTextContent('prov A och B');
    expect(shown).toHaveTextContent('Pappersspel hos bet365');
    expect(shown).toHaveTextContent('Kopian räknar med16,4');
    expect(shown).not.toHaveTextContent('Tillagt i efterhand');
    expect(shownView()).toBe('Tipsterkopian');
    expect(screen.getByText(/Det är inte bevisat att spelen ger vinst/)).toBeInTheDocument();
    expect(row(/^A\. Skott hos bet365, minst 16,7 % värde/)).toHaveTextContent('Kommer efter 100 rättade spel');
    expect(row(/^B\. Skott hos bet365, minst 9,0 % värde/)).toHaveTextContent('Kommer efter 200 rättade spel');
    expect(row(/^D\. Skott på mål hos Unibet, minst 16,7 % värde, bara över/)).toBeInTheDocument();
  });

  it('says what each test answered and what all lines would have given', async () => {
    const graded = (verdict: TipsterTest['verdict'], more: Partial<TipsterTest>) => test({ summary: { ...none, bets: 120, settled: 110, won: 60, profit: 5.5, roi: 0.05 }, verdict, ...more });
    renderApp('/spel?visa=tipsterkopian&klart=ja', { '/api/v1/bets/tipster-copy': data({
      tests: [graded({ status: 'yes', bets: 100, roi: 0.3, error: 0.1, next: null }, {}), graded({ status: 'no', bets: 200, roi: -0.1, error: 0.1, next: null }, { test: 'B' }),
        graded({ status: 'open', bets: 100, roi: 0.05, error: 0.1, next: 200 }, { test: 'C' }), graded({ status: 'open', bets: 200, roi: 0.05, error: 0.1, next: null }, { test: 'D' })],
      all: { ...none, bets: 160, settled: 156, profit: -20.9, roi: -0.134 }, bets: [{ ...bet, status: 'won', profit: 0.95, actual: 17, placedLate: true }],
    }) });
    const shown = await screen.findByRole('article', { name: 'Över 14,5 skott, Arsenal' });
    expect(shown).toHaveTextContent('Vinst +0,95 u');
    expect(shown).toHaveTextContent('Tillagt i efterhand, på oddsen vi hade sparat då.');
    expect(row(/^A\./)).toHaveTextContent('Ja, efter 100 spel');
    expect(row(/^B\./)).toHaveTextContent('Nej, efter 200 spel');
    expect(row(/^C\./)).toHaveTextContent('Oklart efter 100 spel, läses en gång till efter 200');
    expect(row(/^D\./)).toHaveTextContent(/Oklart efter 200 spel$/);
    expect(screen.getByText(/alla 156 linor den räknat på hos bet365 vore resultatet −20,90 u \(−13,4 %\)/)).toBeInTheDocument();
  });

  it('asks for one test when it is chosen, and forgets it when the model changes', async () => {
    const { fetchMock } = renderApp('/spel?visa=tipsterkopian', { '/api/v1/bets/tipster-copy': data() });
    await screen.findByRole('article', { name: 'Över 14,5 skott, Arsenal' });
    fireEvent.click((await openFilters()).getByRole('button', { name: 'Prov D' }));
    await waitFor(() => expect(fetchMock.mock.calls.some(([input]) => /tipster-copy.*test=D/.test(typeof input === 'string' ? input : input instanceof URL ? input.href : input.url))).toBe(true));
    expect(screen.getByRole('button', { name: 'Ta bort filtret Prov D' })).toBeInTheDocument();
    await pickView('Linor som står still');
    expect(screen.queryByRole('button', { name: 'Ta bort filtret Prov D' })).not.toBeInTheDocument();
  });

  it('says when there is nothing to show', async () => {
    renderApp('/spel?visa=tipsterkopian', { '/api/v1/bets/tipster-copy': data({ bets: [], counts: { pending: 0, settled: 0 } }) });
    expect(await screen.findByText('Inga kommande spel just nu')).toBeInTheDocument();
    expect(screen.getByText(/dygnet före match i Premier League/)).toBeInTheDocument();
  });

  it('has a row for each test among all models, with a link to its bets', async () => {
    const result = { bets: 0, settled: 0, won: 0, profit: null, roi: null }, worth = { bets: 0, average: null, spread: null }, stake = { bets: 0, staked: 0, flat: null, value: null, z: null };
    const board: LeaderboardResponse = {
      generatedAt: '2027-01-01T18:05:00Z', begin: '2026-12-30T00:00:00Z', looks: [100, 300], placed: 30, stakes: { from: '2026-12-31T00:00:00Z', needed: 600, per: 0.05, most: 3, all: { profit: stake, worth: stake }, verdict: null },
      models: (['tipsterA', 'tipsterB', 'tipsterC', 'tipsterD'] as const).map((model) => ({ model, ...result, place: null, worth, since: { ...worth, settled: 0 }, verdict: { status: 'early', bets: null }, books: { unibet: result, bet365: result }, stakes: { profit: stake, worth: stake } })),
    };
    renderApp('/spel?visa=topplista', { '/api/v1/bets/leaderboard': board });
    expect(await screen.findByRole('link', { name: 'Tipsterkopian A' })).toHaveAttribute('href', '/spel?visa=tipsterkopian&prov=A');
    expect(screen.getByRole('link', { name: 'Tipsterkopian D' })).toHaveAttribute('href', '/spel?visa=tipsterkopian&prov=D');
  });
});

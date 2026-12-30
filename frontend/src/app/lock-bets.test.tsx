import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { CountSummary, LockBet, LockResponse } from '../domain/count-bets';
import { openFilters, shownView } from '../test/bet-toolbar';
import { renderApp } from '../test/render-app';

const none: CountSummary = { closed: 0, beatClose: 0, closeGain: null, bets: 0, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const bet: LockBet = {
  id: 'l1', model: 'lock_v1', matchKey: 'm1', homeTeamKey: null, awayTeamKey: null, homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: '2026-12-30T20:00:00Z',
  stat: 'shotsOnGoal', stage: '1d', window: '1d', scope: 'home', side: 'over', line: 4.5, odds: 2.2, probability: 0.5, ev: 0.1, safeEv: null, expected: 5, marketExpected: 4.6, placedAt: '2026-12-29T19:00:00Z', minutesBefore: 1500,
  status: 'open', actual: null, profit: null, closingOdds: null, book: 'unibet', placedLate: false, alone: null, needs: { side: 'under', odds: 1.87 }, lock: null,
};
const lock: LockBet['lock'] = { book: 'bet365', side: 'under', line: 5.5, odds: 2, stake: 1.1, profit: 0.1, minutesBefore: 35 };
const data = (more: Partial<LockResponse> = {}): LockResponse => ({
  generatedAt: '2026-12-29T19:01:00Z', needed: 300, summary: { ...none, bets: 1 }, alone: { ...none, bets: 1 }, split: { locked: none, unlocked: { ...none, bets: 1 } }, locked: { bets: 0, settled: 0, profit: null }, late: { bets: 0, settled: 0 },
  worth: { bets: 0, locked: null, alone: null }, curve: [], counts: { pending: 1, settled: 0 }, bets: [bet], hasMore: false, ...more,
});
const open = (more: Partial<LockResponse> = {}, path = '/spel?visa=las') => renderApp(path, { '/api/v1/bets/locks': data(more) });

describe('the model that locks when the odds move', () => {
  it('says what the other side must pay', async () => {
    open();
    expect(await screen.findByRole('article', { name: 'Över 4,5 skott på mål · Arsenal, Arsenal – Chelsea' })).toBeInTheDocument();
    expect(screen.getByText('Inte låst än. Låses om under på samma lina ger minst 1,87.')).toBeInTheDocument();
    expect(shownView()).toBe('Lås om oddset rör sig');
    await openFilters();
    expect(screen.queryByRole('button', { name: 'Skott' })).not.toBeInTheDocument();
    expect(screen.queryByRole('group', { name: 'Spelbolag' })).not.toBeInTheDocument();
  });

  it('shows the second bet and what is safe', async () => {
    open({ bets: [{ ...bet, needs: null, lock }], locked: { bets: 1, settled: 0, profit: 0.1 } });
    expect(await screen.findByText(/Under 5,5 skott på mål hos bet365 till 2,00, insats 1,10 u, 35 min före\. Ger minst \+0,10 u vad som än händer\./)).toBeInTheDocument();
    expect(screen.queryByText(/Inte låst än/)).not.toBeInTheDocument();
    expect(screen.getByText('1 av 1 spel är låsta, 0 av dem rättade')).toBeInTheDocument();
  });

  it('counts every bet, beside the same bets without locks', async () => {
    const graded = { ...none, bets: 2, settled: 2, won: 1, expectedEv: 0.1, roi: -0.45, profit: -0.9 };
    open({
      bets: [{ ...bet, status: 'won', actual: 3, profit: 0.1, alone: -1, needs: null, lock }, { ...bet, id: 'l2', matchKey: 'm2', status: 'lost', actual: 3, profit: -1, alone: -1, needs: null }],
      summary: graded, alone: { ...graded, won: 0, roi: -1, profit: -2 },
      split: { locked: { ...graded, bets: 1, settled: 1, won: 1, roi: 0.1, profit: 0.1 }, unlocked: { ...graded, bets: 1, settled: 1, won: 0, roi: -1, profit: -1 } }, locked: { bets: 1, settled: 1, profit: 0.1 }, worth: { bets: 2, locked: 0.021, alone: -0.034 }, counts: { pending: 0, settled: 2 }, late: { bets: 1, settled: 1 },
    }, '/spel?visa=las&klart=ja');
    expect(await screen.findByText('Utan lås hade det blivit −1,00 u.')).toBeInTheDocument();
    expect(screen.getByText('Gick aldrig att låsa, så det första spelet fick avgöra.')).toBeInTheDocument();
    expect(screen.getByRole('row', { name: /^Utan lås/ })).toHaveTextContent('−2,00 u (−100,0 %)');
    expect(screen.getByRole('row', { name: /^Låsta/ })).toHaveTextContent('+0,10 u (+10,0 %)');
    expect(screen.getByRole('row', { name: /^Olåsta/ })).toHaveTextContent('−1,00 u (−100,0 %)');
    expect(screen.getByText('0 av 1 vunna. Vanliga spel som kan förlora')).toBeInTheDocument();
    expect(screen.getByText('2 spel. −3,4 % utan lås')).toBeInTheDocument();
    expect(screen.getByText('1 av 300 spel rättade innan vi dömer modellen.')).toBeInTheDocument();
  });

  it('still opens on an answer cached before the split was added', async () => {
    const old = data();
    delete old.split;
    renderApp('/spel?visa=las', { '/api/v1/bets/locks': old });
    expect(await screen.findByText('0 av 1')).toBeInTheDocument();
    expect(screen.queryByRole('table', { name: 'Låsta och olåsta spel' })).not.toBeInTheDocument();
  });

  it('says that nothing is proven and when bets appear', async () => {
    open({ bets: [], summary: none, alone: none, counts: { pending: 0, settled: 0 } });
    expect(await screen.findByText('Idén är inte bevisad.')).toBeInTheDocument();
    expect(screen.getByText(/på en lina som båda bolagen brukar sälja/)).toBeInTheDocument();
    expect(screen.queryByRole('table')).not.toBeInTheDocument();
  });
});

import { renderHook, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { isNew, useNewSince } from '../data/last-visit';
import type { CountBet } from '../domain/count-bets';
import { dailyAnswer, dailyBet } from '../test/daily';
import { renderApp } from '../test/render-app';

const KEY = 'ullebets.last-visit.v1';
const HOUR = 3_600_000;
const now = Date.now();
const iso = (time: number) => new Date(time).toISOString();
const saved = () => JSON.parse(window.localStorage.getItem(KEY)!) as { last: number; since: number | null };
const see = (time: number) => renderHook(() => useNewSince(iso(time))).result.current;

const summary = { closed: 0, beatClose: 0, closeGain: null, bets: 0, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const bet = {
  id: 'a', matchKey: 'sofascore:1', homeTeamKey: 'l:1', awayTeamKey: 'l:2', homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: iso(now + 30 * HOUR),
  model: 'average_218', stat: 'shotsOnGoal', stage: '1d', window: '1d', scope: 'home', side: 'over', line: 5.5, odds: 1.63, probability: 0.64, ev: 0.042, safeEv: 0.007,
  expected: 6.6, marketExpected: 6, placedAt: iso(now - HOUR), minutesBefore: 1800, status: 'open', actual: null, profit: null, closingOdds: null,
} as CountBet;
const old = { ...bet, id: 'b', stat: 'totalShots', line: 12.5, placedAt: iso(now - 9 * HOUR) } as CountBet;
const body = {
  generatedAt: iso(now), model: null, closing: { stats: [], tips: [] }, comparison: { matches: 0, prices: 0, models: [] }, summary,
  counts: { pending: 2, settled: 0 }, curve: [], cells: [], bets: [bet, old], hasMore: false,
};

describe('new since the last visit', () => {
  beforeEach(() => window.localStorage.clear());
  afterEach(() => window.localStorage.clear());

  it('marks nothing the first time, and keeps the marks for the whole visit', () => {
    expect(see(now - 5 * HOUR)).toBeNull();
    expect(see(now)).toBe(now - 5 * HOUR);
    // Ten minutes later on another page it is still the same visit.
    expect(see(now + 600_000)).toBe(now - 5 * HOUR);
    expect(saved().last).toBe(now + 600_000);
    expect(see(now + 5 * HOUR)).toBe(now + 600_000);
  });

  it('is not turned back by an older answer, and survives broken storage', () => {
    window.localStorage.setItem(KEY, JSON.stringify({ last: now, since: null }));
    expect(see(now - HOUR)).toBeNull();
    expect(saved().last).toBe(now);
    for (const broken of ['{fel', '7', 'null', '{"last":"i går"}']) { window.localStorage.setItem(KEY, broken); expect(see(now)).toBeNull(); }
    expect(isNew(iso(now), null)).toBe(false);
  });

  it('counts and marks the new bets on the start page and among all bets', async () => {
    window.localStorage.setItem(KEY, JSON.stringify({ last: now - 4 * HOUR, since: null }));
    const daily = dailyAnswer({ bets: [dailyBet({ id: 'a', placedAt: bet.placedAt }), dailyBet({ id: 'b', stat: 'cornerKicks', placedAt: old.placedAt })] });
    const { unmount } = renderApp('/', { '/api/v1/bets/daily': daily, '/api/v1/bets': body, '/api/v1/schedule': { matches: [] } });
    const best = within(await screen.findByRole('region', { name: 'Dagens spel' }));
    expect(await best.findByText('1 nytt spel')).toBeInTheDocument();
    expect(best.getAllByText('Nytt')).toHaveLength(1);
    unmount();
    renderApp('/spel', { '/api/v1/bets': body });
    expect(await screen.findAllByText('Nytt')).toHaveLength(1);
  });
});

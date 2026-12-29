import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { CountSummary, StandingBet, StandingResponse } from '../domain/count-bets';
import { renderApp } from '../test/render-app';

const none: CountSummary = { closed: 0, beatClose: 0, closeGain: null, bets: 0, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const bet: StandingBet = {
  id: 'standing_line_v1:b', matchKey: 'm1', homeTeamKey: null, awayTeamKey: null, homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: '2026-12-30T20:00:00Z',
  stat: 'shotsOnGoal', stage: 'last', window: 'last', scope: 'home', side: 'over', line: 4.5, odds: 1.8, probability: 0.58, ev: 0.046, safeEv: null, expected: 5.2, marketExpected: 4.8, placedAt: '2026-12-30T19:00:00Z', minutesBefore: 60,
  status: 'open', actual: null, profit: null, closingOdds: null, book: 'bet365', since: '2026-12-29T08:00:00Z', stoodHours: 34.8, goalsBefore: { home: 1.58, away: 1.35 }, goalsNow: { home: 1.82, away: 1.19 }, worth: null,
};
const data = (more: Partial<StandingResponse> = {}): StandingResponse => ({
  generatedAt: '2026-12-30T19:05:00Z', needed: 300, summary: { ...none, bets: 1 }, worth: { bets: 0, average: null }, sides: { over: { ...none, bets: 1 }, under: none }, curve: [], counts: { pending: 1, settled: 0 }, bets: [bet], hasMore: false, ...more,
});

describe('bets on lines that stood still', () => {
  it('shows how long the line stood and how the goals moved', async () => {
    renderApp('/spel?visa=still', { '/api/v1/bets/standing': data() });
    const row = await screen.findByRole('article', { name: 'Över 4,5 skott på mål, Arsenal' });
    expect(row).toHaveTextContent('Pappersspel hos bet365');
    expect(row).toHaveTextContent('Linan har stått still i 35 timmar. Väntade mål gick från 1,58–1,35 till 1,82–1,19.');
    expect(row).not.toHaveTextContent('Unibets sista odds');
    expect(screen.getByText(/0 av 300 spel rättade\. Modellen är inte bevisad/)).toBeInTheDocument();
  });

  it('shows the result and what Unibet thought at the end', async () => {
    renderApp('/spel?visa=still&klart=ja', { '/api/v1/bets/standing': data({ worth: { bets: 1, average: 0.03 }, bets: [{ ...bet, status: 'won', profit: 0.8, actual: 7, worth: 0.03 }] }) });
    const row = await screen.findByRole('article', { name: 'Över 4,5 skott på mål, Arsenal' });
    expect(row).toHaveTextContent('Vinst +0,80 u');
    expect(row).toHaveTextContent('Enligt Unibets sista odds var spelet värt +3,0 %.');
  });

  it('says what it waits for', async () => {
    renderApp('/spel?visa=still', { '/api/v1/bets/standing': data({ bets: [], summary: none }) });
    expect(await screen.findByText(/linan står kvar/)).toBeInTheDocument();
  });
});

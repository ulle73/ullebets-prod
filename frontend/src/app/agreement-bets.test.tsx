import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { AgreementBet, AgreementResponse, CountSummary } from '../domain/count-bets';
import { openFilters } from '../test/bet-toolbar';
import { renderApp } from '../test/render-app';

const none: CountSummary = { closed: 0, beatClose: 0, closeGain: null, bets: 0, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const bet: AgreementBet = {
  id: 'agreement_v1:b', matchKey: 'm1', homeTeamKey: null, awayTeamKey: null, homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: '2026-12-30T20:00:00Z',
  stat: 'shotsOnGoal', stage: '1d', window: '1d', scope: 'home', side: 'over', line: 5.5, odds: 2.3, probability: 0.48, ev: 0.104, safeEv: null, expected: null, marketExpected: null, placedAt: '2026-12-29T20:00:00Z', minutesBefore: 1440,
  status: 'open', actual: null, profit: null, closingOdds: null, book: 'bet365', from: 'disagreement', agrees: { from: 'average_218', book: 'unibet', line: 4.5, odds: 2 }, cornerLeague: false,
};
const data = (more: Partial<AgreementResponse> = {}): AgreementResponse => ({
  generatedAt: '2026-12-29T21:00:00Z', needed: 100, summary: { ...none, bets: 1 }, books: { unibet: none, bet365: { ...none, bets: 1 } }, curve: [], counts: { pending: 1, settled: 0 }, bets: [bet], hasMore: false, ...more,
});

describe('the bets two ways of counting agree on', () => {
  it('shows the bet and the one that came first', async () => {
    renderApp('/spel?visa=ense', { '/api/v1/bets/agreement': data() });
    const row = await screen.findByRole('article', { name: 'Över 5,5 skott på mål, Arsenal' });
    expect(row).toHaveTextContent('Pappersspel hos bet365');
    expect(row).toHaveTextContent('Modell 218 tog det först2,00');
    expect(row).toHaveTextContent('Första spelet: över 4,5 hos Unibet.');
    expect(screen.getByText(/0 av 100 spel rättade\. Modellen är inte bevisad/)).toBeInTheDocument();
    await openFilters();
    expect(screen.queryByRole('group', { name: 'Spelbolag' })).not.toBeInTheDocument();
  });

  it('shows the result, and says nothing about the first bet when it was the same', async () => {
    renderApp('/spel?visa=ense&klart=ja', { '/api/v1/bets/agreement': data({ bets: [{ ...bet, status: 'won', profit: 1.3, actual: 7, agrees: { from: 'bestPrice', book: 'bet365', line: 5.5, odds: 2.3 } }] }) });
    expect(await screen.findByRole('article', { name: 'Över 5,5 skott på mål, Arsenal' })).toHaveTextContent('Vinst +1,30 u');
    expect(screen.queryByText(/Första spelet/)).not.toBeInTheDocument();
  });

  it('says that such bets are rare', async () => {
    renderApp('/spel?visa=ense', { '/api/v1/bets/agreement': data({ bets: [], summary: none }) });
    expect(await screen.findByText(/ovanligt att båda sätten tar samma spel/)).toBeInTheDocument();
  });
});

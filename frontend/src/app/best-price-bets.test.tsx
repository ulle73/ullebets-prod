import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { BestPriceBet, BestPriceResponse, CountSummary } from '../domain/count-bets';
import { openFilters, shownView } from '../test/bet-toolbar';
import { renderApp } from '../test/render-app';

const none: CountSummary = { closed: 0, beatClose: 0, closeGain: null, bets: 0, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const bet: BestPriceBet = {
  id: 'b1', model: 'best_price_v1', matchKey: 'm1', homeTeamKey: null, awayTeamKey: null, homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: '2026-12-30T20:00:00Z',
  stat: 'shotsOnGoal', stage: '1d', window: '1d', scope: 'home', side: 'over', line: 4.5, odds: 2.1, probability: 0.52, ev: 0.09, safeEv: 0.02, expected: 5.1, marketExpected: 4.6, placedAt: '2026-12-29T19:00:00Z', minutesBefore: 1500,
  status: 'open', actual: null, profit: null, closingOdds: null, book: 'bet365', otherOdds: 2, placedLate: false,
};
const data = (more: Partial<BestPriceResponse> = {}): BestPriceResponse => ({
  generatedAt: '2026-12-29T19:01:00Z', needed: 300, matches: 4, summary: { ...none, bets: 1 }, late: { bets: 0, settled: 0 }, books: { unibet: none, bet365: { ...none, bets: 1 } },
  sameBets: { best: { ...none, bets: 2, settled: 2, won: 1, roi: 0.05, profit: 0.1 }, other: { ...none, bets: 2, settled: 2, won: 1, roi: 0, profit: 0 }, gain: 0.05 }, curve: [],
  counts: { pending: 1, settled: 0 }, bets: [bet], hasMore: false, ...more,
});

describe('218 at the bookmaker that pays most', () => {
  it('shows where the bet was made and what the other one paid', async () => {
    renderApp('/spel?visa=pris', { '/api/v1/bets/best-price': data() });
    expect(await screen.findByRole('article', { name: 'Över 4,5 skott på mål · Arsenal, Arsenal – Chelsea' })).toHaveTextContent('Bolagen tror4,6');
    expect(screen.getByText(/betalar 2,10\. Unibet betalar 2,00, så vi får 5,0 % mer\./)).toBeInTheDocument();
    expect(shownView()).toBe('Bästa pris');
    await openFilters();
    expect(screen.queryByRole('group', { name: 'Spelbolag' })).not.toBeInTheDocument();
    expect(screen.queryByText('Hörnor')).not.toBeInTheDocument();
  });

  it('says when only one bookmaker has the bet or both pay the same', async () => {
    renderApp('/spel?visa=pris', { '/api/v1/bets/best-price': data({ bets: [{ ...bet, otherOdds: null }, { ...bet, id: 'b2', stat: 'totalShots', otherOdds: 2.1 }] }) });
    expect(await screen.findByText(/Unibet har inte det här spelet\./)).toBeInTheDocument();
    expect(screen.getByText(/Unibet betalar lika mycket\./)).toBeInTheDocument();
  });

  it('compares the same bets at both odds and says that nothing is proven', async () => {
    renderApp('/spel?visa=pris', { '/api/v1/bets/best-price': data() });
    expect(await screen.findByRole('row', { name: /Spel som båda har, till bästa odds/ })).toHaveTextContent('+0,10 u (+5,0 %)');
    expect(screen.getByRole('row', { name: /Samma spel hos det andra bolaget/ })).toHaveTextContent('2');
    expect(screen.getByText(/0 av 300 spel rättade\. Modellen är inte bevisad/)).toBeInTheDocument();
  });

  it('marks bets that were added afterwards and never counts them towards the verdict', async () => {
    renderApp('/spel?visa=pris', { '/api/v1/bets/best-price': data({ bets: [{ ...bet, placedLate: true }], summary: { ...none, bets: 8, settled: 5, won: 3 }, late: { bets: 7, settled: 4 } }) });
    expect(await screen.findByText(/Tillagt i efterhand, på oddsen vi hade sparat då/)).toBeInTheDocument();
    expect(screen.getByText(/1 av 300 spel rättade/)).toBeInTheDocument();
    expect(screen.getByText(/7 av spelen är tillagda i efterhand/)).toBeInTheDocument();
  });

  it('says when bets appear', async () => {
    renderApp('/spel?visa=pris', { '/api/v1/bets/best-price': data({ bets: [], matches: 0, summary: none, sameBets: { best: none, other: none, gain: null } }) });
    expect(await screen.findByText(/när vi har läst odds hos båda bolagen samtidigt/)).toBeInTheDocument();
    expect(screen.queryByRole('table')).not.toBeInTheDocument();
  });
});

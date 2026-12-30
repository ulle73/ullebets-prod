import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { ConditionsBet, ConditionsResponse, CountSummary } from '../domain/count-bets';
import { openFilters, shownView } from '../test/bet-toolbar';
import { renderApp } from '../test/render-app';

const none: CountSummary = { closed: 0, beatClose: 0, closeGain: null, bets: 0, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const bet: ConditionsBet = {
  id: 'c1', model: 'conditions_v1', matchKey: 'm1', homeTeamKey: null, awayTeamKey: null, homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: '2026-12-30T20:00:00Z',
  stat: 'totalShots', stage: '1d', window: '1d', scope: 'home', side: 'over', line: 14.5, odds: 2.1, probability: 0.52, ev: 0.09, safeEv: 0.02, expected: 15.1, marketExpected: 14.6, placedAt: '2026-12-29T19:00:00Z', minutesBefore: 1500,
  status: 'open', actual: null, profit: null, closingOdds: null, book: 'bet365', placedLate: false, same218: false,
  weather: { wind: 21.6, rain: 3.4, change: 0.024 }, coach: { change: { home: 0, away: 0 }, home: null, away: null },
};
const data = (more: Partial<ConditionsResponse> = {}): ConditionsResponse => ({
  generatedAt: '2026-12-29T19:01:00Z', needed: 300, matches: 4, newCoaches: 1, summary: { ...none, bets: 1 }, with218: { ...none, bets: 2 }, late: { bets: 0, settled: 0 },
  nearer: [{ stat: 'totalShots', matches: 0, better: 0 }, { stat: 'cornerKicks', matches: 9, better: 5 }], curve: [], counts: { pending: 1, settled: 0 }, bets: [bet], hasMore: false, ...more,
});
const open = (more: Partial<ConditionsResponse> = {}) => renderApp('/spel?visa=vader', { '/api/v1/bets/conditions': data(more) });

describe('218 with the weather and new coaches', () => {
  it('shows the forecast, what it changed and where the bet was made', async () => {
    open();
    expect(await screen.findByRole('article', { name: 'Över 14,5 skott · Arsenal, Arsenal – Chelsea' })).toHaveTextContent('Bolagen tror14,6');
    expect(screen.getByText('Prognosen: 22 km/h vind och 3,4 mm regn. Vädret ändrade skott +2,4 % mot en vanlig dag där.')).toBeInTheDocument();
    expect(screen.getByText(/Modell 218 tog inte det här spelet\./)).toBeInTheDocument();
    expect(screen.queryByText(/Ny tränare i/)).not.toBeInTheDocument();
    expect(shownView()).toBe('Väder och tränare');
    await openFilters();
    expect(screen.queryByRole('group', { name: 'Spelbolag' })).not.toBeInTheDocument();
  });

  it('names a new coach and what the change did', async () => {
    open({ bets: [{ ...bet, same218: true, coach: { change: { home: 0.031, away: -0.012 }, home: { name: 'Ny Tränare', matches: 1 }, away: null } }] });
    expect(await screen.findByText('Ny tränare i Arsenal: Ny Tränare, 1 match.')).toBeInTheDocument();
    expect(screen.getByText('Tränarbytet ändrade skott: Arsenal +3,1 %, Chelsea −1,2 %.')).toBeInTheDocument();
    expect(screen.getByText(/Modell 218 tog samma spel/)).toBeInTheDocument();
  });

  it('says that nothing is proven and compares with 218', async () => {
    open();
    expect(await screen.findByText('Idén är inte bevisad.')).toBeInTheDocument();
    expect(screen.getByText('Gissade bättre än modell 218: hörnor i 5 av 9 matcher. Hälften är slump.')).toBeInTheDocument();
    expect(screen.getByRole('row', { name: /Modell 218 på samma odds/ })).toHaveTextContent('2');
  });

  it('marks bets that were added afterwards', async () => {
    open({ bets: [{ ...bet, placedLate: true }], summary: { ...none, bets: 5, settled: 3 }, late: { bets: 4, settled: 2 } });
    expect(await screen.findByText(/Tillagt i efterhand/)).toBeInTheDocument();
    expect(screen.getByText(/1 av 300 spel rättade/)).toBeInTheDocument();
  });

  it('says when bets appear', async () => {
    open({ bets: [], matches: 0, newCoaches: 0, summary: none, with218: none, nearer: [] });
    expect(await screen.findByText(/hämtat prognosen/)).toBeInTheDocument();
    expect(screen.queryByRole('table')).not.toBeInTheDocument();
  });
});

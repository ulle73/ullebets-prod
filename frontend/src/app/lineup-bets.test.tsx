import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { CountSummary, LineupBet, LineupBetsResponse } from '../domain/count-bets';
import { renderApp } from '../test/render-app';

const none: CountSummary = { closed: 0, beatClose: 0, closeGain: null, bets: 0, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const bet: LineupBet = {
  id: 'l1', model: 'lineup_v1', matchKey: 'm1', homeTeamKey: null, awayTeamKey: null, homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: '2026-12-30T20:00:00Z',
  stat: 'shotsOnGoal', stage: '30m', window: '30m', scope: 'home', side: 'over', line: 4.5, odds: 2.1, probability: 0.52, ev: 0.09, safeEv: 0.02, expected: 5.1, marketExpected: 4.6, placedAt: '2026-12-30T19:00:00Z', minutesBefore: 59,
  status: 'open', actual: null, profit: null, closingOdds: null, change: { home: 0.021, away: -0.013 }, absent: { home: ['B. Saka'], away: [] }, same218: false,
};
const data = (more: Partial<LineupBetsResponse> = {}): LineupBetsResponse => ({
  generatedAt: '2026-12-30T19:01:00Z', needed: 300, matches: 4, unknown: 1, summary: { ...none, bets: 1 }, with218: { ...none, bets: 2, settled: 2, won: 1, roi: 0.05, profit: 0.1 }, curve: [],
  counts: { pending: 1, settled: 0 }, bets: [bet], hasMore: false, ...more,
});

describe('the model that knows the line-ups', () => {
  it('shows what the line-ups changed, who is missing and what 218 said', async () => {
    renderApp('/spel?visa=elvor', { '/api/v1/bets/lineups': data() });
    expect(await screen.findByRole('article', { name: 'Över 4,5 skott på mål · Arsenal, Arsenal – Chelsea' })).toHaveTextContent('2,10');
    expect(screen.getByText(/Elvorna ändrade: Arsenal \+2,1 %, Chelsea −1,3 %\. Modell 218 tog inte det här spelet/)).toBeInTheDocument();
    expect(screen.getByText('Startar inte för Arsenal: B. Saka.')).toBeInTheDocument();
    expect(screen.queryByText(/Startar inte för Chelsea/)).not.toBeInTheDocument();
  });

  it('says that the idea failed on old matches and compares on the same odds', async () => {
    renderApp('/spel?visa=elvor', { '/api/v1/bets/lineups': data() });
    expect(await screen.findByText('Idén klarade inte testet på gamla matcher.')).toBeInTheDocument();
    expect(screen.getByText(/4 matcher bedömda, 0 av 300 spel rättade\. 1 matcher hoppades över/)).toBeInTheDocument();
    expect(screen.getByRole('row', { name: /Modell 218 på samma odds/ })).toHaveTextContent('+0,10 u (+5,0 %)');
    expect(screen.queryByRole('group', { name: 'Spelbolag' })).not.toBeInTheDocument();
    expect(screen.queryByRole('group', { name: 'Modell' })).not.toBeInTheDocument();
    expect(screen.queryByText('Hörnor')).not.toBeInTheDocument();
  });

  it('says when bets appear', async () => {
    renderApp('/spel?visa=elvor', { '/api/v1/bets/lineups': data({ bets: [], matches: 0, unknown: 0, summary: none, with218: none }) });
    expect(await screen.findByText(/tidigast när startelvorna är klara/)).toBeInTheDocument();
    expect(screen.queryByRole('table')).not.toBeInTheDocument();
  });
});

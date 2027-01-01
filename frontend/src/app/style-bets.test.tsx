import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { CountSummary, StyleBet, StyleResponse } from '../domain/count-bets';
import { openFilters } from '../test/bet-toolbar';
import { renderApp } from '../test/render-app';

const none: CountSummary = { closed: 0, beatClose: 0, closeGain: null, bets: 0, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const bet: StyleBet = {
  id: 'style_leagues_v1:m1:shotsOnGoal', model: 'style_leagues_v1', matchKey: 'm1', homeTeamKey: null, awayTeamKey: null, homeTeamName: 'Hibernian', awayTeamName: 'St. Mirren', leagueName: 'Scottish Premiership', startTime: '2026-12-30T19:45:00Z',
  stat: 'shotsOnGoal', stage: '1d', window: '1d', scope: 'home', side: 'over', line: 4.5, odds: 2.1, probability: 0.51, ev: 0.071, safeEv: null, expected: 5.2, marketExpected: 4.4, placedAt: '2026-12-29T20:00:00Z', minutesBefore: 1425,
  status: 'open', actual: null, profit: null, closingOdds: null, leagueKey: 'scottish-premiership',
};
const data = (more: Partial<StyleResponse> = {}): StyleResponse => ({
  generatedAt: '2026-12-29T21:00:00Z', needed: 100, judged: 7, summary: { ...none, bets: 1 }, leagues: [{ ...none, bets: 1, key: 'scottish-premiership', name: 'Scottish Premiership' }, { ...none, key: 'primeira-liga', name: 'Primeira Liga' }],
  curve: [], counts: { pending: 1, settled: 0 }, bets: [bet], hasMore: false, ...more,
});

describe('the model for Scotland and Portugal', () => {
  it('shows the bet, says that nothing is proven, and offers no other statistic', async () => {
    renderApp('/spel?visa=ligor', { '/api/v1/bets/style': data() });
    expect(await screen.findByRole('article', { name: /4,5 skott på mål/ })).toHaveTextContent('Hibernian');
    expect(screen.getByText('Ingen vinst är bevisad.')).toBeInTheDocument();
    expect(screen.getByText('7 matcher bedömda, 0 av 100 spel rättade.')).toBeInTheDocument();
    expect(screen.getByRole('table', { name: 'Resultat per liga' })).toHaveTextContent('Primeira Liga');
    // One list, one result: how much is staked is the only choice.
    expect((await openFilters()).getAllByRole('group').map((group) => group.getAttribute('aria-label'))).toEqual(['Insats på varje spel']);
  });

  it('says why there is often no bet', async () => {
    renderApp('/spel?visa=ligor', { '/api/v1/bets/style': data({ bets: [], summary: none, judged: 1 }) });
    expect(await screen.findByText(/De flesta matcher ger inget spel/)).toBeInTheDocument();
    expect(screen.getByText('1 match bedömda, 0 av 100 spel rättade.')).toBeInTheDocument();
  });
});

import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { CompareResponse } from '../domain/count-bets';
import { openFilters } from '../test/bet-toolbar';
import { renderApp } from '../test/render-app';

const side = { lines: 0, matches: 0, unibet: 0, bet365: 0, ratio: null };
const data: CompareResponse = {
  generatedAt: '2026-12-29T20:00:00Z', graded: 6, needed: 300,
  table: [
    { stat: 'totalShots', sides: { over: { lines: 13, matches: 5, unibet: 1, bet365: 12, ratio: 0.124 }, under: side }, nearest: { matches: 4, unibet: 3, bet365: 1, miss: { unibet: 2.04, bet365: 2.5 } } },
    { stat: 'cornerKicks', sides: { over: side, under: { lines: 3, matches: 1, unibet: 2, bet365: 1, ratio: -0.01 } }, nearest: { matches: 0, unibet: 0, bet365: 0, miss: null } },
  ],
  matches: [{
    matchKey: 'm1', homeTeamKey: null, awayTeamKey: null, homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: '2026-12-30T20:00:00Z', readAt: '2026-12-29T19:50:00Z',
    lines: [
      { stat: 'totalShots', scope: 'home', line: 10.5, over: { unibet: 1.8, bet365: 2, best: 'bet365' }, under: { unibet: null, bet365: 1.72, best: null } },
      { stat: 'cornerKicks', scope: 'all', line: 9.5, over: { unibet: 1.9, bet365: 1.8, best: 'unibet' }, under: { unibet: 1.9, bet365: 1.9, best: null } },
    ],
  }],
};

describe('the best odds', () => {
  it('are marked on every line both sell', async () => {
    renderApp('/spel?visa=jamfor', { '/api/v1/bets/compare': data });
    const row = await screen.findByRole('row', { name: /Skott 10,5/ });
    expect(row).toHaveTextContent('Arsenal');
    expect(within(row).getAllByTitle('Högsta oddset').map((cell) => cell.textContent)).toEqual(['2,00']);
    expect(within(screen.getByRole('row', { name: /Hörnor 9,5/ })).getAllByTitle('Högsta oddset').map((cell) => cell.textContent)).toEqual(['1,90']);
    await openFilters();
    expect(screen.queryByRole('group', { name: 'Spelbolag' })).not.toBeInTheDocument();
  });

  it('come with a table of who is best at what, which says how few matches it stands on', async () => {
    renderApp('/spel?visa=jamfor', { '/api/v1/bets/compare': data });
    expect(await screen.findByText(/Bygger på 6 av 300 matcher\. Det är för få/)).toBeInTheDocument();
    const row = screen.getByRole('row', { name: /Över på skott/ });
    expect(row).toHaveTextContent('+12,4 %');
    expect(row).toHaveTextContent('Unibet 3, bet365 1av 4 matcher. Fel i snitt 2,0 mot 2,5');
    expect(screen.queryByRole('row', { name: /Under på skott/ })).not.toBeInTheDocument();
    expect(screen.getByRole('row', { name: /Under på hörnor/ })).toBeInTheDocument();
  });

  it('follow the choice of statistic and say when nothing is there', async () => {
    renderApp('/spel?visa=jamfor&typ=shotsOnGoal', { '/api/v1/bets/compare': data });
    expect(await screen.findByText('Inga matcher att jämföra just nu')).toBeInTheDocument();
    expect(screen.getByText('Inga rättade matcher än')).toBeInTheDocument();
  });
});

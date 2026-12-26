import { fireEvent, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { ScheduledMatch } from '../domain/types';
import { renderApp } from '../test/render-app';

const next: ScheduledMatch = {
  matchKey: 'sofascore:1', sourceMatchId: 1, sourceDate: '2026-12-26', startTime: '2026-12-26T15:00:00Z', leagueKey: 'pl', leagueName: 'Premier League',
  homeTeamKey: 'l:1', awayTeamKey: 'l:2', homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', statusType: 'notstarted', state: 'upcoming', homeScore: null, awayScore: null, resultFetchedAt: null, bets: 2,
};
const other: ScheduledMatch = { ...next, matchKey: 'sofascore:2', leagueName: 'La Liga', homeTeamName: 'Betis', awayTeamName: 'Getafe', bets: 0 };
const done: ScheduledMatch = { ...next, matchKey: 'sofascore:3', startTime: '2026-12-24T15:00:00Z', homeTeamName: 'Everton', awayTeamName: 'Fulham', state: 'finished', homeScore: 2, awayScore: 1, bets: 0 };

describe('matches page', () => {
  beforeEach(() => { vi.spyOn(Date, 'now').mockReturnValue(Date.parse('2026-12-25T12:00:00Z')); });
  afterEach(() => { vi.restoreAllMocks(); });

  it('lists upcoming matches with kickoff and the number of our bets', async () => {
    renderApp('/matcher', { '/api/v1/schedule': { matches: [done, next, other] } });
    const line = await screen.findByRole('link', { name: /Arsenal.*Chelsea/ });
    expect(line).toHaveTextContent('16:00');
    expect(line).toHaveTextContent('2 spel');
    expect(line).toHaveAttribute('href', '/matcher/match-1');
    expect(screen.queryByText('Everton')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Med våra spel' }));
    expect(screen.queryByText('Betis')).not.toBeInTheDocument();
  });

  it('says when a match is being played', async () => {
    vi.mocked(Date.now).mockReturnValue(Date.parse('2026-12-26T15:30:00Z'));
    renderApp('/matcher', { '/api/v1/schedule': { matches: [next, { ...other, startTime: '2026-12-26T13:00:00Z' }] } });
    expect(await screen.findByRole('link', { name: /Arsenal.*Chelsea/ })).toHaveTextContent('Pågår');
    expect(screen.getByRole('link', { name: /Betis/ })).toHaveTextContent('Väntar på resultat');
  });

  it('starts loading a match when the user points at it', async () => {
    const { fetchMock } = renderApp('/matcher', { '/api/v1/schedule': { matches: [next] } });
    fireEvent.pointerEnter(await screen.findByRole('link', { name: /Arsenal/ }));
    expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining('/matches/match-1'), expect.anything());
  });

  it('shows the score of played matches and filters by name', async () => {
    renderApp('/matcher?visa=spelade', { '/api/v1/schedule': { matches: [done, next] } });
    expect(await screen.findByRole('link', { name: /Everton/ })).toHaveTextContent('2–1');
    fireEvent.change(screen.getByRole('searchbox'), { target: { value: 'liverpool' } });
    expect(screen.getByText('Inga matcher här')).toBeInTheDocument();
  });
});

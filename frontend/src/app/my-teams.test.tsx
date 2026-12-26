import { fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { FollowTeam } from '../components/FollowTeam';
import { myNextMatches } from '../data/my-teams';
import type { ScheduledMatch } from '../domain/types';
import { renderApp } from '../test/render-app';

const match = (id: number, home: string, away: string, startTime: string, state = 'upcoming') => ({
  matchKey: `sofascore:${id}`, sourceMatchId: id, sourceDate: startTime.slice(0, 10), startTime, leagueKey: 'pl', leagueName: 'Premier League', homeTeamKey: `pl:${home}`, awayTeamKey: `pl:${away}`,
  homeTeamName: home, awayTeamName: away, statusType: null, state, homeScore: null, awayScore: null, resultFetchedAt: null, bets: 0,
}) as unknown as ScheduledMatch;
const matches = [match(1, 'Arsenal', 'Chelsea', '2026-12-26T15:00:00Z'), match(2, 'Fulham', 'Everton', '2026-12-26T15:00:00Z'), match(3, 'Leeds', 'Arsenal', '2026-12-29T15:00:00Z')];

describe('teams the visitor follows', () => {
  beforeEach(() => { window.localStorage.clear(); vi.spyOn(Date, 'now').mockReturnValue(Date.parse('2026-12-25T12:00:00Z')); });
  afterEach(() => { vi.restoreAllMocks(); window.localStorage.clear(); });

  it('remembers a team and forgets it again', () => {
    const { unmount } = render(<FollowTeam teamKey="pl:Arsenal" />);
    fireEvent.click(screen.getByRole('button', { name: 'Följ laget' }));
    expect(screen.getByRole('button', { name: 'Du följer laget' })).toHaveAttribute('aria-pressed', 'true');
    unmount();
    render(<FollowTeam teamKey="pl:Arsenal" />);
    fireEvent.click(screen.getByRole('button', { name: 'Du följer laget' }));
    expect(screen.getByRole('button', { name: 'Följ laget' })).toBeInTheDocument();
  });

  it('shows only their matches, and says how to follow when there are none', async () => {
    renderApp('/matcher?spel=mina', { '/api/v1/schedule': { matches } });
    expect(await screen.findByText('Du följer inga lag än')).toBeInTheDocument();
    document.body.innerHTML = '';
    window.localStorage.setItem('ullebets.my-teams.v1', '["pl:Arsenal"]');
    renderApp('/matcher?spel=mina', { '/api/v1/schedule': { matches } });
    expect(await screen.findByRole('link', { name: /Leeds.*Arsenal/ })).toBeInTheDocument();
    expect(screen.queryByText('Fulham')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Lägg 2 matcher i kalendern' })).toBeInTheDocument();
  });

  it('puts the next match of each team first on the start page', async () => {
    window.localStorage.setItem('ullebets.my-teams.v1', '["pl:Arsenal"]');
    renderApp('/', { '/api/v1/schedule': { matches } });
    const mine = (await screen.findByRole('heading', { name: 'Mina lag' })).closest('div')!;
    expect(within(mine).getAllByRole('listitem')).toHaveLength(1);
    expect(mine).toHaveTextContent('Chelsea');
  });

  it('takes one match for each team, once if they meet, and skips broken storage', () => {
    const now = Date.parse('2026-12-25T12:00:00Z');
    expect(myNextMatches(matches, ['pl:Arsenal', 'pl:Chelsea', 'pl:Leeds'], now).map((row) => row.matchKey)).toEqual(['sofascore:1', 'sofascore:3']);
    expect(myNextMatches([match(4, 'Arsenal', 'Leeds', '2026-12-26T15:00:00Z', 'postponed')], ['pl:Arsenal'], now)).toEqual([]);
    window.localStorage.setItem('ullebets.my-teams.v1', '{fel');
    render(<FollowTeam teamKey="pl:Arsenal" />);
    expect(screen.getByRole('button', { name: 'Följ laget' })).toBeInTheDocument();
  });
});

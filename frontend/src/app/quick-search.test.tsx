import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { renderApp } from '../test/render-app';

const habits = {
  leagues: [{ leagueKey: 'premier-league', leagueName: 'Premier League' }, { leagueKey: 'la-liga', leagueName: 'La Liga' }],
  teams: [{ teamKey: 'la-liga:1', teamName: 'Atlético Madrid', leagueKey: 'la-liga', profileDate: null, habits: null }, { teamKey: 'premier-league:2', teamName: 'Arsenal', leagueKey: 'premier-league', profileDate: null, habits: null }],
};
const match = {
  matchKey: 'sofascore:7', sourceMatchId: 7, sourceDate: '2099-01-02', startTime: '2099-01-02T15:00:00Z', leagueKey: 'la-liga', leagueName: 'La Liga', homeTeamKey: 'la-liga:1', awayTeamKey: 'la-liga:9',
  homeTeamName: 'Atlético Madrid', awayTeamName: 'Getafe', statusType: 'notstarted', state: 'upcoming', homeScore: null, awayScore: null, resultFetchedAt: null, bets: 0,
};
const responses = { '/api/v1/habits': habits, '/api/v1/schedule': { matches: [match] } };

describe('quick search', () => {
  it('opens with a key, finds the team, its match and the league, and goes to the first with Enter', async () => {
    renderApp('/matcher', responses);
    fireEvent.keyDown(document.body, { key: '/' });
    const dialog = await screen.findByRole('dialog', { name: 'Sök' });
    expect(await within(dialog).findByRole('link', { name: 'La Liga' })).toHaveAttribute('href', '/liga/la-liga');
    const field = within(dialog).getByRole('searchbox');
    fireEvent.change(field, { target: { value: 'atletico' } });
    expect(within(within(dialog).getByRole('region', { name: 'Lag' })).getAllByRole('link')).toHaveLength(1);
    expect(within(dialog).getByRole('link', { name: /Atlético Madrid – Getafe/ })).toHaveAttribute('href', '/matcher/match-7');
    fireEvent.keyDown(field, { key: 'ArrowDown' });
    expect(within(dialog).getAllByRole('link')[0]).toHaveFocus();
    fireEvent.keyDown(field, { key: 'Enter' });
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    expect(await screen.findByText(/Lagprofilen|Laget|Lagprofil/)).toBeInTheDocument();
  });

  it('says so when nothing fits, and leaves the slash alone in a field', async () => {
    renderApp('/matcher', responses);
    fireEvent.keyDown(await screen.findByRole('searchbox'), { key: '/' });
    expect(screen.queryByRole('dialog')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Sök lag, match eller liga' }));
    const dialog = await screen.findByRole('dialog');
    await within(dialog).findByRole('link', { name: 'La Liga' });
    fireEvent.change(within(dialog).getByRole('searchbox'), { target: { value: 'xyz' } });
    expect(within(dialog).getByText('Ingen träff.')).toBeInTheDocument();
  });
});

import { fireEvent, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { HabitTeam, Shooter, Trait } from '../domain/habits';
import { findings } from '../domain/habits';
import { renderApp } from '../test/render-app';

const trait = (value: number, leagueAverage: number, clear: boolean, rank: number): Trait => ({ value, leagueAverage, expected: value, matches: 15, clear, rank, teams: 20 });
const shooter = (name: string, nextShot: number, nextOnTarget: number): Shooter => ({ playerId: name.length, name, position: 'F', matches: 10, shots: 20, onTarget: 8, matchesWithShot: 9, matchesOnTarget: 5, last: [2, 0, 3], lastOnTarget: [1, 0, 1], nextShot, nextOnTarget });
const team = (teamKey: string, teamName: string, shots: number, shooters: Shooter[]): HabitTeam => ({
  teamKey, teamName, leagueKey: 'premier-league', profileDate: '2026-12-25',
  habits: { version: 'habits_v1', matches: 15, traits: { shots: trait(shots, 13, shots > 16, shots > 16 ? 2 : 11), counters: trait(1.1, 1, false, 5) }, form: { totalShots: { matches: 5, average: 14, opponentNormal: 12 } }, shooters },
});
const teams = [team('a', 'Everton', 12, [shooter('Ett', 0.5, 0.4)]), team('b', 'Arsenal', 17, [shooter('Två', 0.8, 0.25)])];
const habits = { leagues: [{ leagueKey: 'premier-league', leagueName: 'Premier League' }], teams };
const schedule = { matches: [{ matchKey: 'sofascore:7', startTime: '2026-12-26T16:00:00Z', leagueKey: 'premier-league', leagueName: 'Premier League', homeTeamKey: 'a', awayTeamKey: 'b', homeTeamName: 'Everton', awayTeamName: 'Arsenal', state: 'scheduled', homeScore: null, awayScore: null, bets: 0 }] };
const responses = { '/api/v1/habits': habits, '/api/v1/schedule': schedule };

describe('statistics page', () => {
  beforeEach(() => { vi.spyOn(Date, 'now').mockReturnValue(Date.parse('2026-12-25T12:00:00Z')); });
  afterEach(() => { vi.restoreAllMocks(); });

  it('sorts the teams by the habit the user picks and marks only what is clear', async () => {
    renderApp('/statistik', responses);
    const names = () => screen.getAllByRole('rowheader').map((cell) => cell.textContent);
    await screen.findByRole('cell', { name: '17,0' });
    expect(names()).toEqual([expect.stringContaining('Arsenal'), expect.stringContaining('Everton')]);
    expect(screen.getByRole('cell', { name: '17,0' })).toHaveClass('is-high');
    expect(screen.getByRole('cell', { name: '12,0' })).not.toHaveClass('is-low');
    fireEvent.click(screen.getByRole('button', { name: 'Skott' }));
    expect(names()[0]).toContain('Everton');
  });

  it('ranks the shooters by chance, for shots and for shots on target, with the next match', async () => {
    renderApp('/statistik?visa=skyttar', responses);
    expect(await screen.findByText('80 %')).toBeInTheDocument();
    const names = () => screen.getAllByRole('rowheader').map((cell) => cell.textContent);
    expect(names()[0]).toContain('Två');
    expect(screen.getByText('1,25')).toBeInTheDocument();
    expect(await screen.findByRole('link', { name: /borta mot Everton/ })).toHaveAttribute('href', '/matcher/match-7');
    fireEvent.click(within(screen.getByRole('group', { name: 'Skott eller skott på mål' })).getByRole('button', { name: 'På mål' }));
    expect(names()[0]).toContain('Ett');
  });

  it('counts how often a shooter cleared a higher line, without a chance we have not tested', async () => {
    renderApp('/statistik?visa=skyttar&lina=1.5', responses);
    expect(await screen.findByRole('columnheader', { name: 'Över 1,5' })).toBeInTheDocument();
    expect(screen.queryByRole('columnheader', { name: 'Chans nästa match' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Över 0,5' }));
    expect(screen.getByRole('columnheader', { name: 'Chans nästa match' })).toBeInTheDocument();
  });

  it('says so when the numbers are not calculated yet', async () => {
    renderApp('/statistik', { ...responses, '/api/v1/habits': { leagues: [], teams: [] } });
    expect(await screen.findByText('Siffrorna är inte klara än')).toBeInTheDocument();
  });

  it('only calls out habits that are clearly different from the league', () => {
    expect(findings('Arsenal', teams[1]!.habits)).toEqual([expect.objectContaining({ key: 'shots', phrase: 'skjuter mycket', value: '17,0', league: '13,0', rank: '2:a mest i ligan' })]);
    expect(findings('Everton', teams[0]!.habits)).toEqual([]);
    expect(findings('Everton', null)).toEqual([]);
  });
});

import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { expect, it } from 'vitest';
import { clearFavourite, comingFavourites, FAVOURITES } from '../domain/favourites';
import type { HabitTeam } from '../domain/habits';
import type { ScheduledMatch } from '../domain/types';
import { Favourites } from './Favourites';

const rate = (scored: number, given: number) => ({ home: 1.5, away: 1.2, scored, given });
const team = (teamKey: string, scored: number, given: number) => ({ teamKey, teamName: teamKey, leagueKey: 'l', profileDate: '2026-12-26', habits: { goals: rate(scored, given) } }) as unknown as HabitTeam;
const match = (matchKey: string, home: string, away: string, startTime: string, state = 'upcoming') => ({ matchKey, homeTeamKey: home, awayTeamKey: away, homeTeamName: home, awayTeamName: away, startTime, state }) as unknown as ScheduledMatch;
const teams = [team('stark', 1.5, 0.7), team('svag', 0.7, 1.4), team('medel', 1, 1)];
const now = Date.parse('2026-12-26T12:00:00Z');

it('hittar kommande klara favoriter hemma och borta, i spelordning', () => {
  const found = comingFavourites([
    match('sofascore:3', 'svag', 'stark', '2026-12-28T12:00:00Z'), match('sofascore:1', 'stark', 'svag', '2026-12-27T12:00:00Z'),
    match('sofascore:2', 'medel', 'medel', '2026-12-27T12:00:00Z'), match('sofascore:4', 'stark', 'svag', '2026-12-25T12:00:00Z'),
    match('sofascore:5', 'stark', 'okänd', '2026-12-29T12:00:00Z'), match('sofascore:6', 'stark', 'svag', '2026-12-29T12:00:00Z', 'postponed'),
  ], teams, now);
  expect(found.map((row) => [row.match.matchKey, row.side])).toEqual([['sofascore:1', 'home'], ['sofascore:3', 'away']]);
  expect(clearFavourite(rate(1, 1), rate(1, 1))).toBeNull();
  expect(clearFavourite(null, rate(1, 1))).toBeNull();
});

it('andelarna är hela', () => {
  for (const { rows } of Object.values(FAVOURITES)) for (const row of rows) expect(Math.abs(row.most.reduce((a, b) => a + b) - 100)).toBeLessThanOrEqual(1);
});

it('visar vem som får flest och kan byta till favoriten borta', async () => {
  render(<MemoryRouter><Favourites coming={comingFavourites([match('sofascore:1', 'stark', 'svag', '2026-12-27T12:00:00Z')], teams, now)} loading={false} /></MemoryRouter>);
  expect(within(screen.getAllByRole('row', { name: /Gula kort/ })[0]!).getByText('2,2').tagName).toBe('STRONG');
  expect(screen.getByRole('link', { name: /stark.*hemma mot svag/ })).toHaveAttribute('href', '/matcher/match-1');
  expect(screen.getByRole('heading', { name: 'Går det att tjäna på?' })).toBeInTheDocument();
  expect(screen.getByRole('row', { name: /Favoriten ligger under/ })).toHaveTextContent(/7,5\+7\s%, kan vara slump3,0−16\s%/);
  await userEvent.click(screen.getByRole('button', { name: 'Favoriten borta' }));
  expect(screen.getByText(/Från 79 matcher/)).toBeInTheDocument();
});

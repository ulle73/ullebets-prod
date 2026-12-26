import type { HabitTeam, GoalRate } from './habits';
import { goalsBefore } from './live-goals';
import type { ScheduledMatch } from './types';

/** Averages a match, and in how many per cent of the matches each had the most. `real`: holds with home advantage and league set aside. */
export interface FavouriteRow { name: string; favourite: number; other: number; most: [favourite: number, equal: number, other: number]; real: boolean; }

/**
 * Matches where one team was expected to score at least 0.69 more goals than the other, a third of all. Measured 2026-12-26 with
 * scripts/offline_v2/measure_favourite_counts.py; against Unibet's lines in test_favourite_lines.py. Goals are what the favourite is chosen by, so they are no finding of their own.
 */
export const CLEAR_FAVOURITE = 0.69;
export const FAVOURITES: Record<'home' | 'away', { matches: number; rows: FavouriteRow[] }> = {
  home: { matches: 374, rows: [
    { name: 'Skott', favourite: 17.8, other: 10.4, most: [79, 3, 18], real: true },
    { name: 'Skott på mål', favourite: 6.2, other: 3.5, most: [76, 7, 16], real: true },
    { name: 'Hörnor', favourite: 6.4, other: 3.9, most: [66, 8, 25], real: true },
    { name: 'Gula kort', favourite: 1.6, other: 2.2, most: [23, 24, 52], real: true },
    { name: 'Fouls', favourite: 11.1, other: 11.9, most: [40, 9, 51], real: true },
    { name: 'Offside', favourite: 2.0, other: 1.7, most: [45, 22, 33], real: false },
    { name: 'Mål', favourite: 2.1, other: 1.0, most: [65, 21, 14], real: true },
  ] },
  away: { matches: 79, rows: [
    { name: 'Skott', favourite: 16.7, other: 12.7, most: [66, 4, 30], real: true },
    { name: 'Skott på mål', favourite: 6.3, other: 4.7, most: [56, 8, 37], real: true },
    { name: 'Hörnor', favourite: 5.8, other: 4.2, most: [63, 8, 29], real: true },
    { name: 'Gula kort', favourite: 1.5, other: 2.0, most: [28, 18, 54], real: true },
    { name: 'Fouls', favourite: 10.3, other: 12.3, most: [39, 4, 57], real: true },
    { name: 'Offside', favourite: 1.7, other: 1.8, most: [41, 24, 35], real: false },
    { name: 'Mål', favourite: 2.4, other: 1.3, most: [56, 27, 18], real: true },
  ] },
};

/** Unibet's last line before kickoff and what it was, averages: scripts/offline_v2/test_favourite_lines.py, 150 to 168 matches, 2026-12-26. */
export const FAVOURITE_LINES: { name: string; favourite: [line: number, was: number]; other: [line: number, was: number] }[] = [
  { name: 'Skott', favourite: [17.7, 17.7], other: [10.7, 11.0] },
  { name: 'Skott på mål', favourite: [6.1, 6.5], other: [3.4, 3.8] },
  { name: 'Hörnor', favourite: [5.9, 6.3], other: [3.5, 4.0] },
  { name: 'Gula kort', favourite: [1.7, 1.6], other: [2.3, 2.3] },
  { name: 'Offside', favourite: [2.5, 2.2], other: [2.2, 1.7] },
];

/**
 * Shots in 30 minutes by the score, penalties left out, and per cent more or less than the same teams take when level at that time of the match.
 * Measured 2026-12-26 with scripts/offline_v2/test_state_strength.py: 280 matches with a clear favourite, which trailed in 89 and led in 218.
 * `real`: the 95 % interval leaves out no change.
 */
export interface StateShots { shots: number; change: number | null; real: boolean; }
export const FAVOURITE_STATES: { name: string; favourite: StateShots; other: StateShots }[] = [
  { name: 'Favoriten ligger under', favourite: { shots: 7.5, change: 7, real: false }, other: { shots: 3.0, change: -16, real: true } },
  { name: 'Det står lika', favourite: { shots: 5.9, change: null, real: true }, other: { shots: 3.1, change: null, real: true } },
  { name: 'Favoriten leder', favourite: { shots: 5.3, change: -26, real: true }, other: { shots: 4.3, change: 23, real: true } },
];

export interface ComingFavourite { match: ScheduledMatch; side: 'home' | 'away'; goals: [home: number, away: number]; }

export function clearFavourite(home: GoalRate | null | undefined, away: GoalRate | null | undefined): Omit<ComingFavourite, 'match'> | null {
  if (!home || !away) return null;
  const goals = goalsBefore(home, away);
  return Math.abs(goals[0] - goals[1]) >= CLEAR_FAVOURITE ? { side: goals[0] > goals[1] ? 'home' : 'away', goals } : null;
}

/** Coming matches with a clear favourite, in the order they are played. */
export function comingFavourites(matches: ScheduledMatch[], teams: HabitTeam[], now: number): ComingFavourite[] {
  const rates = new Map(teams.map((team) => [team.teamKey, team.habits.goals]));
  return matches.flatMap((match) => {
    if (!match.startTime || match.state !== 'upcoming' || Date.parse(match.startTime) < now) return [];
    const found = clearFavourite(rates.get(match.homeTeamKey ?? ''), rates.get(match.awayTeamKey ?? ''));
    return found ? [{ match, ...found }] : [];
  }).sort((a, b) => Date.parse(a.match.startTime!) - Date.parse(b.match.startTime!));
}

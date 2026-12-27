import { describe, expect, it } from 'vitest';
import type { TeamHabits, Trait } from './habits';
import { matchBrief, strengthFromOdds } from './match-brief';

const trait = (value: number, rank: number, clear = true): Trait => ({ value, leagueAverage: 13, expected: value, matches: 15, clear, rank, rankLow: 21 - rank, teams: 20 });
const team = (scored: number, over: Partial<TeamHabits> = {}): TeamHabits => ({ version: 'habits_v1', matches: 15, traits: {}, form: {}, shooters: [], goals: { home: 1.5, away: 1.5, scored, given: 1 }, ...over });
const shooter = (name: string, shots: number, matches: number) => ({ playerId: shots, name, position: 'F', matches, shots, onTarget: 0, matchesWithShot: 0, matchesOnTarget: 0, last: [], lastOnTarget: [], nextShot: null, nextOnTarget: null });

describe('matchBrief', () => {
  it('names the favourite the odds have', () => {
    expect(strengthFromOdds({ home: 0.2, away: 0.57 })).toBe('slight-away');
    expect(strengthFromOdds({ home: 0.66, away: 0.14 })).toBe('home');
    expect(strengthFromOdds({ home: 0.38, away: 0.33 })).toBe('even');
  });

  it('names the stronger team in three steps', () => {
    const strength = (home: number, away: number) => matchBrief(team(home), team(away))?.goals?.strength;
    expect(strength(1, 1)).toBe('even');
    expect(strength(1.3, 1)).toBe('slight-home');
    expect(strength(1, 1.3)).toBe('slight-away');
    expect(strength(1.6, 1)).toBe('home');
    expect(strength(1, 1.6)).toBe('away');
  });

  it('keeps only habits among the five highest or lowest in the league', () => {
    const view = matchBrief(team(1, { traits: { shots: trait(17, 2), corners: trait(16, 9), fouls: trait(18, 1, false) } }), team(1, { traits: { shots: trait(9, 17) } }));
    expect(view?.teams.home.findings.map((row) => row.rank)).toEqual(['2:a mest i ligan']);
    expect(view?.teams.away.findings.map((row) => row.rank)).toEqual(['4:e minst i ligan']);
  });

  it('leaves out a shooter with too few matches', () => {
    const view = matchBrief(team(1, { shooters: [shooter('Ny', 12, 3), shooter('Van', 20, 10)] }), team(1));
    expect(view?.teams.home.shooter?.name).toBe('Van');
    expect(view?.teams.away.shooter).toBeNull();
  });

  it('mentions a count only when it is far from the league', () => {
    const counts = (own: number) => ({ nextCounts: { fouls: { home: 11, away: 11, own, drawn: 0 } } });
    expect(matchBrief(team(1, counts(0.5)), team(1, counts(0.5)))?.count).toBeNull();
    expect(matchBrief(team(1, counts(2)), team(1, counts(2)))?.count).toEqual({ name: 'Fouls', value: 26, league: 22 });
  });

  it('says nothing without numbers', () => {
    expect(matchBrief(undefined, undefined)).toBeNull();
    expect(matchBrief(team(1, { goals: null }), team(1, { goals: null }))).toBeNull();
  });
});

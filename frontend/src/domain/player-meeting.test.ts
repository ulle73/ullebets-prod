import { describe, expect, it } from 'vitest';
import type { PlayerCounts, TeamHabits } from './habits';
import { meetingChance, opponentPull } from './player-meeting';

const player = (over: Partial<PlayerCounts> = {}): PlayerCounts => ({ playerId: 1, name: 'Test', position: 'M', matches: 5, minutes: [90, 90, 90, 90, 90], fouls: [2, 1, 2, 1, 2], fouled: [1, 1, 1, 1, 1], tackles: [0, 0, 0, 0, 0], ...over });
const team = (own: number, drawn: number) => ({ nextCounts: { fouls: { home: 10, away: 12, own, drawn } } }) as unknown as TeamHabits;

describe('meetingChance', () => {
  it('reads the league level at the right venue and the right gap', () => {
    expect(opponentPull('fouls', 'home', team(3, 1))).toBeCloseTo(1.1);
    expect(opponentPull('fouls', 'away', team(3, 1))).toBeCloseTo(13 / 12);
    expect(opponentPull('fouled', 'home', team(3, 1))).toBeCloseTo(15 / 12);
    expect(opponentPull('fouls', 'home', undefined)).toBeNull();
  });

  it('follows the rule that was checked and rises with the opponent', () => {
    // By hand: -19.0311 + 17.8934 - 0.3519 ln 91 + 0.6965 + 1.4365 ln 2.6 = -0.6560
    expect(meetingChance(player(), 'fouls', 'home', team(0, 0))).toBeCloseTo(0.3416, 3);
    expect(meetingChance(player(), 'fouls', 'home', team(0, 2))!).toBeGreaterThan(meetingChance(player(), 'fouls', 'home', team(0, -2))!);
    expect(meetingChance(player(), 'fouled', 'home', team(3, 0))!).toBeGreaterThan(meetingChance(player(), 'fouled', 'home', team(-3, 0))!);
  });

  it('says nothing without the opponent, the position or five matches', () => {
    const late = player({ minutes: [20, 20, 20, 20, 20] });
    expect(meetingChance(late, 'fouls', 'home', team(0, 0))).toBeNull();
    expect(meetingChance(late, 'fouled', 'home', team(0, 0))).not.toBeNull();
    expect(meetingChance(player(), 'fouls', 'home', null)).toBeNull();
    expect(meetingChance(player({ position: null }), 'fouls', 'home', team(0, 0))).toBeNull();
    expect(meetingChance(player({ minutes: [90, 90, 90, 90] }), 'fouls', 'home', team(0, 0))).toBeNull();
  });

  it('has its own rule for offsides, and none until they have been counted', () => {
    const rival = { nextCounts: { offsides: { home: 2, away: 1.8, own: 0, drawn: 1 } } } as unknown as TeamHabits;
    expect(opponentPull('offsides', 'home', rival)).toBeCloseTo(1.5);
    // By hand: -1.2963 + 0.0949 - 0.2537 ln 91 + 0.0981 + 3.3168 ln 1.4 + 1.2871 ln 1.5 = -0.6098
    expect(meetingChance(player({ position: 'F', offsides: [1, 0, 1, 0, 0] }), 'offsides', 'home', rival)).toBeCloseTo(0.3521, 3);
    expect(meetingChance(player({ position: 'F' }), 'offsides', 'home', rival)).toBeNull();
  });
});

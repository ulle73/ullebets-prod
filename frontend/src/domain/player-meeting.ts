import type { PlayerCounts, TeamHabits } from './habits';

export type MeetingCount = 'fouls' | 'fouled' | 'offsides';

/**
 * Chance to go over the line below in this match for a player who takes part. Weights and check: scripts/offline_v2/test_player_meeting.py, test 3. Fitted before 15 September,
 * at most 2.1 points off in every fifth of 24,155 players in 945 later matches. Only this line passed, so there is no chance for the others.
 * Offsides: test_player_offsides.py, at most 1.5 points off in 22,574 players in 948 matches. Too high for the very highest, so not used in the list over all leagues.
 */
const WEIGHTS: Record<MeetingCount, { start: number; position: Record<string, number>; minutes: number; full: number; own: number; opponent: number }> = {
  fouls: { start: -19.0311, position: { D: 17.9331, M: 17.8934, F: 17.8777 }, minutes: -0.3519, full: 0.6965, own: 1.4365, opponent: 0.6454 },
  fouled: { start: -4.0469, position: { D: 0.5617, M: 0.7818, F: 0.9168 }, minutes: 0.136, full: 0.0932, own: 2.2351, opponent: 1.459 },
  offsides: { start: -1.2963, position: { D: -0.806, M: -0.5852, F: 0.0949 }, minutes: -0.2537, full: 0.0981, own: 3.3168, opponent: 1.2871 },
};
export const MEETING_LINES: Record<MeetingCount, number> = { fouls: 1.5, fouled: 1.5, offsides: 0.5 };
export const hasMeeting = (stat: string): stat is MeetingCount => stat in MEETING_LINES;
const LEAST = 5;
/** Test 4: the chance to foul was 4.6 points too high for those who play less than this a match, and 3.2 for offsides. */
const LEAST_MINUTES: Record<MeetingCount, number> = { fouls: 30, fouled: 0, offsides: 30 };
const mean = (values: number[]) => values.reduce((total, value) => total + value, 0) / values.length;

/** How many times the league's mean to expect against this opponent: fouls or offsides against it, or fouls it makes. */
export function opponentPull(stat: MeetingCount, side: 'home' | 'away', opponent: TeamHabits | null | undefined): number | null {
  const next = opponent?.nextCounts?.[stat === 'offsides' ? 'offsides' : 'fouls'];
  if (!next) return null;
  const level = stat === 'fouled' ? next[side === 'home' ? 'away' : 'home'] : next[side];
  return level > 0 ? Math.max(0.2, level + (stat === 'fouled' ? next.own : next.drawn)) / level : null;
}

export function meetingChance(player: PlayerCounts, stat: MeetingCount, side: 'home' | 'away', opponent: TeamHabits | null | undefined): number | null {
  const pull = opponentPull(stat, side, opponent);
  const w = WEIGHTS[stat];
  const place = w.position[player.position ?? ''];
  const own = player[stat];
  if (!own || pull === null || place === undefined || player.minutes.length < LEAST || mean(player.minutes) < LEAST_MINUTES[stat]) return null;
  const last = player.minutes.slice(-3);
  const score = w.start + place + w.minutes * Math.log1p(mean(player.minutes)) + w.full * (last.filter((minutes) => minutes >= 60).length / last.length)
    + w.own * Math.log1p(mean(own)) + w.opponent * Math.log(pull);
  return 1 / (1 + Math.exp(-score));
}

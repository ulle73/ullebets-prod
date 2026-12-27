import type { PlayerCounts, TeamHabits } from './habits';

export type MeetingCount = 'fouls' | 'fouled';

/**
 * Chance of at least two in this match for a player who takes part. Weights and check: scripts/offline_v2/test_player_meeting.py, test 3. Fitted before 15 September,
 * at most 2.1 points off in every fifth of 24,155 players in 945 later matches. Only this line passed, so there is no chance for the others.
 */
const WEIGHTS: Record<MeetingCount, { start: number; position: Record<string, number>; minutes: number; full: number; own: number; opponent: number }> = {
  fouls: { start: -19.0311, position: { D: 17.9331, M: 17.8934, F: 17.8777 }, minutes: -0.3519, full: 0.6965, own: 1.4365, opponent: 0.6454 },
  fouled: { start: -4.0469, position: { D: 0.5617, M: 0.7818, F: 0.9168 }, minutes: 0.136, full: 0.0932, own: 2.2351, opponent: 1.459 },
};
export const MEETING_LINE = 1.5;
const LEAST = 5;
/** Test 4: the chance to foul was 4.6 points too high for those who play less than this a match. */
const LEAST_MINUTES: Record<MeetingCount, number> = { fouls: 30, fouled: 0 };
const mean = (values: number[]) => values.reduce((total, value) => total + value, 0) / values.length;

/** How many times the league's mean to expect against this opponent: fouls against it, or fouls it makes. */
export function opponentPull(stat: MeetingCount, side: 'home' | 'away', opponent: TeamHabits | null | undefined): number | null {
  const next = opponent?.nextCounts?.fouls;
  if (!next) return null;
  const level = stat === 'fouls' ? next[side] : next[side === 'home' ? 'away' : 'home'];
  return level > 0 ? Math.max(0.2, level + (stat === 'fouls' ? next.drawn : next.own)) / level : null;
}

export function meetingChance(player: PlayerCounts, stat: MeetingCount, side: 'home' | 'away', opponent: TeamHabits | null | undefined): number | null {
  const pull = opponentPull(stat, side, opponent);
  const w = WEIGHTS[stat];
  const place = w.position[player.position ?? ''];
  if (pull === null || place === undefined || player.minutes.length < LEAST || mean(player.minutes) < LEAST_MINUTES[stat]) return null;
  const last = player.minutes.slice(-3);
  const score = w.start + place + w.minutes * Math.log1p(mean(player.minutes)) + w.full * (last.filter((minutes) => minutes >= 60).length / last.length)
    + w.own * Math.log1p(mean(player[stat])) + w.opponent * Math.log(pull);
  return 1 / (1 + Math.exp(-score));
}

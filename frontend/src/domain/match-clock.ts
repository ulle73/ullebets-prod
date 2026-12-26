import type { MatchSummary } from './types';

const MINUTE = 60_000;
type Timed = Pick<MatchSummary, 'startTime' | 'state'>;

const sinceKickoff = (startTime: string | null, now: number) => (startTime ? Math.floor((now - Date.parse(startTime)) / MINUTE) : -1);

/** The match list is fetched before kick-off and gets its result hours later. In between the clock tells what is going on. */
export function matchStage(match: Timed, now: number): 'live' | 'waiting' | null {
  if (match.state === 'live') return 'live';
  if (match.state !== 'upcoming') return null;
  const passed = sinceKickoff(match.startTime, now);
  return passed < 0 ? null : passed < 120 ? 'live' : 'waiting';
}

export const STAGE_NAME = { live: 'Pågår', waiting: 'Väntar på resultat' } as const;

/** The match minute by the clock, with three minutes added to the first half and a break of fifteen. */
export function minuteNow(match: Timed, now: number): number | null {
  if (matchStage(match, now) !== 'live') return null;
  const passed = sinceKickoff(match.startTime, now);
  return passed <= 45 ? passed : passed < 63 ? 45 : Math.min(90, passed - 18);
}

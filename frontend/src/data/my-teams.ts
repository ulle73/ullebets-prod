import { useSyncExternalStore } from 'react';
import type { ScheduledMatch } from '../domain/types';

/** The teams a visitor follows. Kept in the browser only, nothing is sent anywhere. */
const STORAGE_KEY = 'ullebets.my-teams.v1';
const listeners = new Set<() => void>();
const NONE: string[] = [];
let raw: string | null = null;
let teams = NONE;

function read(): string[] {
  let now: string | null;
  // Reading can be forbidden in the browser's settings. Then nothing is followed.
  try { now = window.localStorage.getItem(STORAGE_KEY); } catch { return NONE; }
  // The same list object as long as nothing changed, or React would draw forever.
  if (now === raw) return teams;
  raw = now;
  try {
    const parsed: unknown = JSON.parse(now ?? '[]');
    teams = Array.isArray(parsed) ? parsed.filter((key): key is string => typeof key === 'string' && key !== '') : NONE;
  } catch { teams = NONE; }
  return teams;
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  window.addEventListener('storage', listener);
  return () => { listeners.delete(listener); window.removeEventListener('storage', listener); };
}

export const useMyTeams = () => useSyncExternalStore(subscribe, read);

export function toggleTeam(teamKey: string) {
  const now = read();
  const next = now.includes(teamKey) ? now.filter((key) => key !== teamKey) : [...now, teamKey];
  try { window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next)); } catch { return; }
  listeners.forEach((listener) => listener());
}

export const hasTeam = (match: ScheduledMatch, mine: string[]) => [match.homeTeamKey, match.awayTeamKey].some((key) => key !== null && key !== undefined && mine.includes(key));

/** The next match of each followed team, also one being played, in the order they are played. */
export function myNextMatches(matches: ScheduledMatch[], mine: string[], now: number): ScheduledMatch[] {
  const coming = matches.filter((match) => match.startTime && !['finished', 'postponed', 'cancelled'].includes(match.state) && now - Date.parse(match.startTime) < 3 * 3_600_000)
    .sort((a, b) => Date.parse(a.startTime!) - Date.parse(b.startTime!));
  const next = new Set(mine.flatMap((key) => coming.find((match) => hasTeam(match, [key])) ?? []));
  return coming.filter((match) => next.has(match));
}

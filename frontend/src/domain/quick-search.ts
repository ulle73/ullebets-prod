import type { HabitsResponse } from './habits';
import type { ScheduledMatch } from './types';

export interface Hits {
  teams: { key: string; name: string; league: string }[];
  matches: ScheduledMatch[];
  leagues: { key: string; name: string }[];
}

const words = (text: string) => text.normalize('NFD').replace(/\p{M}/gu, '').replace(/[øØ]/g, 'o').toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);

/** 0 is no hit. Every word must start a word in the name, so "man u" finds Manchester United. Initials count too: PSG. */
export function fit(search: string, name: string): number {
  const asked = words(search);
  const own = words(name);
  if (!asked.length) return 0;
  if (own.join(' ').startsWith(asked.join(' '))) return 3;
  if (asked.every((word) => own.some((part) => part.startsWith(word)))) return 2;
  return asked.length === 1 && asked[0]!.length > 1 && own.map((part) => part[0]).join('') === asked[0] ? 1 : 0;
}

function best<T>(rows: T[], score: (row: T) => number, most: number): T[] {
  return rows.map((row) => ({ row, score: score(row) })).filter((hit) => hit.score > 0).sort((a, b) => b.score - a.score).slice(0, most).map((hit) => hit.row);
}

export function quickSearch(search: string, habits: HabitsResponse | undefined, schedule: ScheduledMatch[], now: number): Hits {
  const leagueNames = new Map((habits?.leagues ?? []).map((league) => [league.leagueKey, league.leagueName ?? league.leagueKey]));
  for (const match of schedule) if (match.leagueKey && !leagueNames.has(match.leagueKey)) leagueNames.set(match.leagueKey, match.leagueName ?? match.leagueKey);
  const teams = new Map((habits?.teams ?? []).map((team) => [team.teamKey, { key: team.teamKey, name: team.teamName ?? '', league: leagueNames.get(team.leagueKey) ?? '' }]));
  for (const match of schedule) {
    for (const [key, name] of [[match.homeTeamKey, match.homeTeamName], [match.awayTeamKey, match.awayTeamName]] as const) {
      if (key && name && !teams.has(key)) teams.set(key, { key, name, league: match.leagueName ?? '' });
    }
  }
  const byName = (a: { name: string }, b: { name: string }) => a.name.localeCompare(b.name, 'sv-SE');
  const leagues = [...leagueNames].map(([key, name]) => ({ key, name })).sort(byName);
  if (!words(search).length) return { teams: [], matches: [], leagues };
  // A match stays while it can still be going on.
  const coming = schedule.filter((match) => match.startTime && match.state !== 'finished' && now - Date.parse(match.startTime) < 3 * 3_600_000)
    .sort((a, b) => Date.parse(a.startTime!) - Date.parse(b.startTime!));
  return {
    teams: best([...teams.values()].sort(byName), (team) => fit(search, team.name), 6),
    matches: best(coming, (match) => Math.min(1, fit(search, match.homeTeamName ?? '') + fit(search, match.awayTeamName ?? '') + fit(search, `${match.homeTeamName} ${match.awayTeamName}`)), 5),
    leagues: best(leagues, (league) => fit(search, league.name), 4),
  };
}

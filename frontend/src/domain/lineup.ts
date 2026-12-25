export interface LineupPlayer { playerId: number | null; name: string | null }
export interface LineupTeam {
  formation: string | null;
  starters: Array<LineupPlayer & { position: string | null }>;
  bench: LineupPlayer[];
  missing: Array<LineupPlayer & { doubtful: boolean }>;
}
export interface Lineup { confirmed: boolean; seenAt: string; home: LineupTeam; away: LineupTeam }
export interface Referee { name: string; games: number | null; yellowPerGame: number | null }

/** What the lineup says about one player. `out` means that he will not play. */
export function lineupNote(team: LineupTeam | undefined, confirmed: boolean, playerId: number): { note?: string; out?: boolean } {
  if (!team) return {};
  const has = (players: LineupPlayer[]) => players.some((player) => player.playerId === playerId);
  if (has(team.starters)) return { note: confirmed ? 'startar' : 'väntas starta' };
  if (has(team.bench)) return { note: 'på bänken' };
  const missing = team.missing.find((player) => player.playerId === playerId);
  if (missing && !missing.doubtful) return { note: 'borta', out: true };
  if (confirmed) return { note: 'inte med', out: true };
  return { note: missing ? 'osäker' : 'väntas inte starta' };
}

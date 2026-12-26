import { ordinal } from './recent';

export interface LineupPlayer { playerId: number | null; name: string | null }
export interface LineupTeam {
  formation: string | null;
  starters: Array<LineupPlayer & { position: string | null }>;
  bench: LineupPlayer[];
  missing: Array<LineupPlayer & { doubtful: boolean }>;
}
export interface Lineup { confirmed: boolean; seenAt: string; home: LineupTeam; away: LineupTeam }
export interface Referee {
  name: string; country?: string | null; games: number | null; yellowPerGame: number | null; redPerGame?: number | null;
  /** The other referees from the same country: how many and their mean. */
  peers?: { referees: number; yellowPerGame: number } | null;
}
/** Every referee named before one of our matches. matches: how many of them. */
export interface RefereeRow { name: string; country: string | null; games: number; yellowPerGame: number; redPerGame: number | null; matches: number }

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

/** 0.13 sendings-off per match is easier to read as "var 8:e match". */
export function every(rate: number | null | undefined): string | null {
  if (!rate) return null;
  const matches = Math.round(1 / rate);
  return matches <= 1 ? 'varje match' : `var ${ordinal(matches)} match`;
}

/** What the referee's cards mean beside the others from the same country. */
export function refereeNote(referee: Referee): string | null {
  const { peers, yellowPerGame } = referee;
  if (!peers || yellowPerGame === null) return null;
  const ratio = yellowPerGame / peers.yellowPerGame;
  // Less than a tenth from the mean is nothing to point at.
  const word = ratio >= 1.1 ? 'Visar fler kort än vanligt' : ratio <= 0.9 ? 'Visar färre kort än vanligt' : 'Visar ungefär lika många kort som andra';
  return `${word}: snittet är ${peers.yellowPerGame.toLocaleString('sv-SE', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} för ${peers.referees} domare från samma land.`;
}

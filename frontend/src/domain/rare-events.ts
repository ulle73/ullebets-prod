/**
 * Matches with a penalty and with a red card to a player, by league. Measured 2026-12-26 with scripts/offline_v2/test_penalties.py on 1,502 matches.
 * `penalties` and `reds` are the matches that had one. The chances are the shares pulled toward the mean of the leagues, since some of the difference is
 * luck: made before 15 September they were closer on 715 later matches than one share for all leagues. Championship and Eredivisie have too few matches.
 */
export interface RareEvents { leagueKey: string; league: string; matches: number; penalties: number; penalty: number; reds: number; red: number }

export const RARE_EVENTS: RareEvents[] = [
  { leagueKey: 'ligue-1', league: 'Ligue 1', matches: 199, penalties: 66, penalty: 0.312, reds: 35, red: 0.174 },
  { leagueKey: 'la-liga', league: 'La Liga', matches: 240, penalties: 68, penalty: 0.274, reds: 62, red: 0.236 },
  { leagueKey: 'serie-a', league: 'Serie A', matches: 241, penalties: 58, penalty: 0.238, reds: 28, red: 0.129 },
  { leagueKey: 'brasileirao-serie-a', league: 'Brasileirão Série A', matches: 299, penalties: 64, penalty: 0.215, reds: 61, red: 0.197 },
  { leagueKey: 'bundesliga', league: 'Bundesliga', matches: 190, penalties: 36, penalty: 0.195, reds: 31, red: 0.165 },
  { leagueKey: 'premier-league', league: 'Premier League', matches: 244, penalties: 45, penalty: 0.19, reds: 36, red: 0.153 },
  { leagueKey: 'a-league-men', league: 'A-League Men', matches: 89, penalties: 10, penalty: 0.148, reds: 10, red: 0.138 },
];

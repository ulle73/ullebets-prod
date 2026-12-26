import type { MatchContext, TeamContext } from './recent';
import type { Standings } from './standings';
import type { AutoSelection, ForwardResult, LeagueResponse, MatchDetailResponse, TeamProfileContext, TeamProfileGame, TeamResponse } from './types';

export interface LeagueStatRow {
  teamKey: string;
  teamName: string;
  context: string;
  orientation: string;
  statKey: string;
  period: string;
  value: number;
  rank: number | null;
  leagueAverage: number | null;
}

export interface RichLeagueResponse extends LeagueResponse {
  /** Missing until the night job has fetched it. */
  table?: Standings | null;
  statRows: LeagueStatRow[];
}

export interface RichTeamProfileGame extends TeamProfileGame {
  homeScore: number | null;
  awayScore: number | null;
}

export interface RichTeamProfileContext extends Omit<TeamProfileContext, 'games'> {
  games: RichTeamProfileGame[];
}

export interface RichTeamResponse extends Omit<TeamResponse, 'contexts'> {
  context?: TeamContext | null;
  contexts: {
    home: RichTeamProfileContext | null;
    away: RichTeamProfileContext | null;
  };
}

export interface RichMatchDetailResponse extends MatchDetailResponse {
  context?: MatchContext | null;
  forwardSelections: AutoSelection[];
  forwardResults: ForwardResult[];
}

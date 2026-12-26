import type { TeamShots } from './team-shots';
export interface RecentMatch {
  matchKey: string; startTime: string; atHome: boolean;
  opponentKey: string; opponentName: string | null;
  scored: number; conceded: number;
  /** Goals the chances were worth. */
  expectedScored: number | null; expectedConceded: number | null;
}
export interface Place { position: number; points: number }
/** Matches this season with more goals than the line, goals at both ends, a clean sheet and no goal for the team. */
export interface GoalCounts { matches: number; over15: number; over25: number; over35: number; both: number; clean: number; blank: number }
export interface TeamGoals { all: GoalCounts; home: GoalCounts; away: GoalCounts }
/** `meetings` are seen from the home team. */
export interface MatchContext { home: RecentMatch[]; away: RecentMatch[]; meetings: RecentMatch[]; places: { home: Place | null; away: Place | null }; goals?: { home: TeamGoals | null; away: TeamGoals | null; league: GoalCounts } | null }

/** 1:a, 2:a, 3:e, 11:e, 21:a */
export const ordinal = (n: number) => `${n}:${[1, 2].includes(n % 10) && ![11, 12].includes(n % 100) ? 'a' : 'e'}`;

export interface TeamContext { recent: RecentMatch[]; place: (Place & { teams: number }) | null; goals?: { team: TeamGoals | null; league: GoalCounts } | null; shots?: TeamShots | null }

export const one = (value: number) => value.toLocaleString('sv-SE', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

export const OUTCOME_WORD = { V: 'Vinst', O: 'Oavgjort', F: 'Förlust' };
export const outcome = (match: Pick<RecentMatch, 'scored' | 'conceded'>) => (match.scored > match.conceded ? 'V' : match.scored < match.conceded ? 'F' : 'O');

const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);

export function summary(matches: RecentMatch[]) {
  const measured = matches.filter((match) => match.expectedScored !== null && match.expectedConceded !== null);
  return {
    points: sum(matches.map((match) => ({ V: 3, O: 1, F: 0 })[outcome(match)])),
    scored: sum(matches.map((match) => match.scored)), conceded: sum(matches.map((match) => match.conceded)),
    // Half a sum beside a whole one would mislead, so it needs every match.
    chances: matches.length > 0 && measured.length === matches.length
      ? { scored: sum(matches.map((match) => match.expectedScored!)), conceded: sum(matches.map((match) => match.expectedConceded!)) } : null,
  };
}

export function summaryText(matches: RecentMatch[]): string {
  const { points, scored, conceded, chances } = summary(matches);
  const worth = chances ? `, chanser ${one(chances.scored)}–${one(chances.conceded)}` : '';
  return `${points} poäng på ${matches.length} ${matches.length === 1 ? 'match' : 'matcher'}. Mål ${scored}–${conceded}${worth}.`;
}

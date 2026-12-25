export type TraitKey = 'shots' | 'shotsAgainst' | 'setPieceShare' | 'headerShare' | 'counters' | 'earlyShots' | 'earlyShotsAgainst' | 'boxShareAgainst' | 'firstGoal';
export type FormStat = 'totalShots' | 'shotsOnGoal' | 'cornerKicks';

export interface Trait {
  value: number;
  leagueAverage: number;
  /** The value pulled toward the league, by how few matches it rests on. */
  expected: number;
  matches: number;
  /** Two standard errors or more from the league. */
  clear: boolean;
  /** 1 is the highest value. Missing for teams that have left the league. */
  rank?: number;
  teams?: number;
}

export interface Shooter {
  playerId: number;
  name: string;
  position: string | null;
  matches: number;
  shots: number;
  onTarget: number;
  matchesWithShot: number;
  matchesOnTarget: number;
  last: number[];
  lastOnTarget: number[];
  nextShot: number;
  nextOnTarget: number;
}

export interface TeamHabits {
  version: string;
  matches: number;
  traits: Partial<Record<TraitKey, Trait>>;
  form: Partial<Record<FormStat, { matches: number; average: number; opponentNormal: number }>>;
  shooters: Shooter[];
}

export interface HabitTeam { teamKey: string; teamName: string | null; leagueKey: string; profileDate: string; habits: TeamHabits; }
export interface HabitsResponse { leagues: { leagueKey: string; leagueName: string | null }[]; teams: HabitTeam[]; }

export interface TraitText { label: string; short: string; share?: boolean; high: string; low: string; }

/** Only habits that were shown to last from match to match (scripts/offline_v2/test_team_habits.py). */
export const TRAITS: Record<TraitKey, TraitText> = {
  shots: { label: 'Skott per match', short: 'Skott', high: 'skjuter mycket', low: 'skjuter lite' },
  shotsAgainst: { label: 'Skott emot per match', short: 'Skott emot', high: 'släpper till många skott', low: 'släpper till få skott' },
  earlyShots: { label: 'Skott första 15 minuterna', short: 'Tidiga skott', high: 'kommer i gång snabbt, skott första kvarten', low: 'börjar långsamt, skott första kvarten' },
  earlyShotsAgainst: { label: 'Skott emot första 15 minuterna', short: 'Tidiga emot', high: 'släpper till skott tidigt, första kvarten', low: 'håller tätt tidigt, skott emot första kvarten' },
  counters: { label: 'Skott på kontringar', short: 'Kontringar', high: 'kontrar mycket, skott på kontringar', low: 'kontrar sällan, skott på kontringar' },
  setPieceShare: { label: 'Skott från fasta situationer', short: 'Fasta', share: true, high: 'lever på fasta situationer, andel av skotten', low: 'får få skott från fasta situationer, andel av skotten' },
  headerShare: { label: 'Skott med huvudet', short: 'Nickar', share: true, high: 'nickar ofta mot mål, andel av skotten', low: 'nickar sällan mot mål, andel av skotten' },
  boxShareAgainst: { label: 'Motståndarnas skott från straffområdet', short: 'Emot i boxen', share: true, high: 'släpper in motståndarna i straffområdet, andel av skotten emot', low: 'håller motståndarna utanför straffområdet, andel av skotten emot' },
  firstGoal: { label: 'Gör matchens första mål', short: 'Första målet', share: true, high: 'gör ofta matchens första mål', low: 'gör sällan matchens första mål' },
};
export const TRAIT_KEYS = Object.keys(TRAITS) as TraitKey[];
export const FORM_NAMES: Record<FormStat, string> = { totalShots: 'Skott', shotsOnGoal: 'Skott på mål', cornerKicks: 'Hörnor' };

const text = (value: number, digits: number) => value.toLocaleString('sv-SE', { minimumFractionDigits: digits, maximumFractionDigits: digits });
export const traitValue = (key: TraitKey, value: number) => (TRAITS[key].share ? `${text(value * 100, 0)} %` : text(value, 1));

export interface Finding { key: TraitKey; teamName: string; phrase: string; value: string; league: string; rank: string; size: number; }

/** What stands out, furthest from the league first. Says nothing about habits that could be luck. */
export function findings(teamName: string, habits: TeamHabits | null | undefined): Finding[] {
  return TRAIT_KEYS.flatMap((key) => {
    const trait = habits?.traits[key];
    if (!trait?.clear || !trait.rank || !trait.teams) return [];
    const high = trait.value > trait.leagueAverage;
    const place = high ? trait.rank : trait.teams + 1 - trait.rank;
    const rank = place === 1 ? (high ? 'mest i ligan' : 'minst i ligan') : `${place}:e ${high ? 'mest' : 'minst'} i ligan`;
    return [{ key, teamName, phrase: TRAITS[key][high ? 'high' : 'low'], value: traitValue(key, trait.value), league: traitValue(key, trait.leagueAverage), rank: rank.replace(/^([12]):e/, '$1:a'), size: Math.abs(trait.expected / trait.leagueAverage - 1) }];
  }).sort((a, b) => b.size - a.size);
}

/** The bettor's own break-even odds for a chance. */
export const fairOdds = (chance: number) => (chance <= 0.005 ? '—' : text(1 / chance, 2));
export const share = (chance: number) => `${text(chance * 100, 0)} %`;

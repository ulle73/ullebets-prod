export type TraitKey = 'shots' | 'shotsAgainst' | 'setPieceShare' | 'headerShare' | 'counters' | 'earlyShots' | 'earlyShotsAgainst' | 'boxShareAgainst' | 'firstGoal'
  | 'xg' | 'xgAgainst' | 'onTarget' | 'onTargetAgainst' | 'bigChances' | 'corners' | 'cornersAgainst' | 'possession'
  | 'throwInShots' | 'newStarters' | 'fouls' | 'foulsAgainst' | 'yellowCardsAgainst' | 'offsidesAgainst';
export type TraitGroup = 'shots' | 'style' | 'cards';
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
  /** The place from the bottom. Teams with the same value share a place, so it cannot be worked out from `rank`. */
  rankLow?: number;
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
  /** The minute the player came on or went off in each of the last matches, zero for neither. Missing in profiles from before 27 December. */
  cameOn?: number[];
  wentOff?: number[];
  /** How many of the matches have substitutions saved. */
  changesKnown?: number;
  /** Null when too many of the team's last matches lack shot data. */
  nextShot: number | null;
  nextOnTarget: number | null;
}

/** Free kicks shot straight at goal: most of the team's last ten. Penalties: the last five, newest taker first (scripts/offline_v2/test_set_takers.py). */
export interface Takers {
  freeKicks: { playerId: number; name: string; taken: number; of: number } | null;
  penalties: { playerId: number; name: string; taken: number; scored: number }[];
}

/** How often a player gets a card (scripts/offline_v2/test_player_cards.py). */
export interface Booked {
  playerId: number;
  name: string;
  position: string | null;
  matches: number;
  /** Matches with a card, yellow or red. */
  cards: number;
  last: number[];
  /** Ranks players with few and many matches fairly. Reads too low to be shown as a chance. */
  order: number;
}

export type CountStat = 'fouls' | 'yellowCards' | 'offsides' | 'totalTackle' | 'throwIns' | 'goalKicks';
/** League means at each venue, the team's own gap to them and the gap it draws from opponents. */
export interface NextCount { home: number; away: number; own: number; drawn: number; }

/** Mean goals in the league at each venue, and how many times the league's mean the team scores and gives away. */
export interface GoalRate { home: number; away: number; scored: number; given: number; }

/** Goals and xG, for and against, over the last matches (scripts/offline_v2/test_goal_luck.py). */
export interface GoalLuck { matches: number; goals: number; xg: number; against: number; xgAgainst: number; }
/** Goals beyond the chances over ten matches from which a team is told apart. */
export const CLEAR_LUCK = 2.5;

/** Fouls, fouls won, tackles and passes in the last matches the player took part in, oldest first. */
export interface PlayerCounts {
  playerId: number;
  name: string;
  position: string | null;
  matches: number;
  minutes: number[];
  fouls: number[];
  fouled: number[];
  tackles: number[];
  /** Passes that led to a shot, and assists. Missing in profiles from before 27 December 2026. */
  keyPasses?: number[];
  assists?: number[];
  /** Missing in profiles from before offsides were counted per player. */
  offsides?: number[];
}

export interface TeamHabits {
  version: string;
  matches: number;
  traits: Partial<Record<TraitKey, Trait>>;
  form: Partial<Record<FormStat, { matches: number; average: number; opponentNormal: number }>>;
  shooters: Shooter[];
  /** Missing in profiles from before 27 December 2026, null when nothing is known. */
  takers?: Takers | null;
  /** Missing in profiles from before the cards were counted per player. */
  booked?: Booked[];
  /** Missing until the statistics per player have been fetched for the team's last matches. */
  players?: PlayerCounts[];
  /** How many of the team's last matches have shot data. Missing in older profiles. */
  shotMaps?: { have: number; of: number };
  /** Missing in profiles from before the forecast existed. */
  nextCounts?: Partial<Record<CountStat, NextCount>>;
  /** Missing in older profiles, null for teams with too few matches. */
  goals?: GoalRate | null;
  /** Missing in older profiles, null without enough shot data. */
  luck?: GoalLuck | null;
}

export interface HabitTeam { teamKey: string; teamName: string | null; leagueKey: string; profileDate: string; habits: TeamHabits; }
export type LeagueStat = 'goals' | 'over25' | 'bothScore' | 'homeWin' | 'draw' | 'totalShots' | 'shotsOnGoal' | 'cornerKicks' | 'yellowCards' | 'fouls';
/** Per match, both teams together. clear: 1 clearly above the other leagues, -1 clearly below, 0 could be chance. */
export interface LeagueNumbers { matches: number; from: string; stats: Partial<Record<LeagueStat, { value: number; clear: -1 | 0 | 1 }>>; }
export interface HabitsLeague { leagueKey: string; leagueName: string | null; numbers?: LeagueNumbers | null; }
export interface HabitsResponse { leagues: HabitsLeague[]; teams: HabitTeam[]; }

/** Habits of the same kin say nearly the same thing, so only the strongest is told as a finding. */
export interface TraitText { group?: TraitGroup; kin?: 'attack' | 'defence'; label: string; short: string; share?: boolean; digits?: number; unit?: string; high: string; low: string; }

/** Only habits that were shown to last from match to match (scripts/offline_v2/test_team_habits.py, test_more_team_habits.py and test_squad_habits.py). */
export const TRAITS: Record<TraitKey, TraitText> = {
  shots: { kin: 'attack', label: 'Skott per match', short: 'Skott', high: 'skjuter mycket', low: 'skjuter lite' },
  shotsAgainst: { kin: 'defence', label: 'Skott emot per match', short: 'Skott emot', high: 'släpper till många skott', low: 'släpper till få skott' },
  onTarget: { kin: 'attack', label: 'Skott på mål per match', short: 'På mål', high: 'skjuter ofta på mål', low: 'skjuter sällan på mål' },
  onTargetAgainst: { kin: 'defence', label: 'Skott på mål emot', short: 'På mål emot', high: 'släpper till många skott på mål', low: 'släpper till få skott på mål' },
  xg: { kin: 'attack', digits: 2, label: 'Förväntade mål (xG)', short: 'xG', high: 'skapar mycket, förväntade mål per match', low: 'skapar lite, förväntade mål per match' },
  xgAgainst: { kin: 'defence', digits: 2, label: 'Förväntade mål emot (xG)', short: 'xG emot', high: 'släpper till mycket, förväntade mål emot', low: 'släpper till lite, förväntade mål emot' },
  bigChances: { kin: 'attack', label: 'Stora målchanser', short: 'Stora chanser', high: 'skapar många stora målchanser', low: 'skapar få stora målchanser' },
  corners: { label: 'Hörnor per match', short: 'Hörnor', high: 'får många hörnor', low: 'får få hörnor' },
  cornersAgainst: { label: 'Hörnor emot per match', short: 'Hörnor emot', high: 'släpper till många hörnor', low: 'släpper till få hörnor' },
  possession: { digits: 0, unit: ' %', label: 'Bollinnehav', short: 'Boll', high: 'har mycket boll', low: 'har lite boll' },
  earlyShots: { group: 'style', label: 'Skott första 15 minuterna', short: 'Tidiga skott', high: 'kommer i gång snabbt, skott första kvarten', low: 'börjar långsamt, skott första kvarten' },
  earlyShotsAgainst: { group: 'style', label: 'Skott emot första 15 minuterna', short: 'Tidiga emot', high: 'släpper till skott tidigt, första kvarten', low: 'håller tätt tidigt, skott emot första kvarten' },
  counters: { group: 'style', label: 'Skott på kontringar', short: 'Kontringar', high: 'kontrar mycket, skott på kontringar', low: 'kontrar sällan, skott på kontringar' },
  setPieceShare: { group: 'style', label: 'Skott från fasta situationer', short: 'Fasta', share: true, high: 'lever på fasta situationer, andel av skotten', low: 'får få skott från fasta situationer, andel av skotten' },
  throwInShots: { group: 'style', label: 'Skott efter inkast', short: 'Inkast', high: 'gör inkasten farliga, skott efter inkast', low: 'får sällan skott efter inkast' },
  headerShare: { group: 'style', label: 'Skott med huvudet', short: 'Nickar', share: true, high: 'nickar ofta mot mål, andel av skotten', low: 'nickar sällan mot mål, andel av skotten' },
  boxShareAgainst: { group: 'style', label: 'Motståndarnas skott från straffområdet', short: 'Emot i boxen', share: true, high: 'släpper in motståndarna i straffområdet, andel av skotten emot', low: 'håller motståndarna utanför straffområdet, andel av skotten emot' },
  newStarters: { group: 'style', label: 'Nya i startelvan från match till match', short: 'Nya i elvan', high: 'byter ofta i startelvan, nya spelare från match till match', low: 'startar nästan med samma elva varje match, nya spelare' },
  firstGoal: { group: 'style', label: 'Gör matchens första mål', short: 'Första målet', share: true, high: 'gör ofta matchens första mål', low: 'gör sällan matchens första mål' },
  fouls: { group: 'cards', label: 'Fouls per match', short: 'Fouls', high: 'gör många fouls', low: 'gör få fouls' },
  foulsAgainst: { group: 'cards', label: 'Motståndarnas fouls', short: 'Fouls emot', high: 'blir ofta foulade', low: 'blir sällan foulade' },
  yellowCardsAgainst: { group: 'cards', label: 'Motståndarnas gula kort', short: 'Gula kort emot', high: 'får ofta motståndarna varnade', low: 'får sällan motståndarna varnade' },
  offsidesAgainst: { group: 'cards', label: 'Motståndarnas offside', short: 'Offside emot', high: 'fångar ofta motståndarna i offside', low: 'fångar sällan motståndarna i offside' },
};
export const TRAIT_KEYS = Object.keys(TRAITS) as TraitKey[];
export const TRAIT_GROUPS: [TraitGroup, string][] = [['shots', 'Skott och chanser'], ['style', 'Spelstil'], ['cards', 'Fouls, kort och offside']];
export const groupKeys = (group: TraitGroup) => TRAIT_KEYS.filter((key) => (TRAITS[key].group ?? 'shots') === group);
/** Groups with at least one number, so that nothing empty can be chosen. */
export const groupsIn = (teams: TeamHabits[]) => TRAIT_GROUPS.filter(([group]) => groupKeys(group).some((key) => teams.some((team) => team.traits[key])));
export const FORM_NAMES: Record<FormStat, string> = { totalShots: 'Skott', shotsOnGoal: 'Skott på mål', cornerKicks: 'Hörnor' };

const text = (value: number, digits: number) => value.toLocaleString('sv-SE', { minimumFractionDigits: digits, maximumFractionDigits: digits });
export const traitValue = (key: TraitKey, value: number) => (TRAITS[key].share ? `${text(value * 100, 0)} %` : `${text(value, TRAITS[key].digits ?? 1)}${TRAITS[key].unit ?? ''}`);

export interface Finding { key: TraitKey; teamName: string; phrase: string; value: string; league: string; rank: string; /** 1 is the most, or the least, in the league. */ place: number; size: number; }

/** The style of play and the shooters then rest on older matches. The limit is MOST_MAPS in teamprofiles/habits.py. */
export const lacksShotData = (habits: TeamHabits | null | undefined) => Boolean(habits?.shotMaps && habits.shotMaps.have < 0.8 * habits.shotMaps.of);

/** No shots stored for any match: not old numbers, but none. Leagues that were just added are like this. */
export const hasNoShots = (habits: TeamHabits | null | undefined) => habits?.shotMaps?.have === 0 && !habits.shooters.length;

/** What stands out, furthest from the league first. Says nothing about habits that could be luck. */
export function findings(teamName: string, habits: TeamHabits | null | undefined): Finding[] {
  return TRAIT_KEYS.flatMap((key) => {
    const trait = habits?.traits[key];
    if (!trait?.clear || !trait.rank || !trait.teams || (TRAITS[key].group === 'style' && key !== 'newStarters' && lacksShotData(habits))) return [];
    const high = trait.value > trait.leagueAverage;
    const place = high ? trait.rank : trait.rankLow ?? trait.teams + 1 - trait.rank;
    const rank = place === 1 ? (high ? 'mest i ligan' : 'minst i ligan') : `${place}:e ${high ? 'mest' : 'minst'} i ligan`;
    return [{ key, teamName, phrase: TRAITS[key][high ? 'high' : 'low'], value: traitValue(key, trait.value), league: traitValue(key, trait.leagueAverage), rank: rank.replace(/^([12]):e/, '$1:a'), place, size: Math.abs(trait.expected / trait.leagueAverage - 1) }];
  }).sort((a, b) => b.size - a.size)
    .filter((row, index, rows) => !TRAITS[row.key].kin || rows.findIndex((other) => TRAITS[other.key].kin === TRAITS[row.key].kin) === index);
}

export const COUNT_NAMES: Record<CountStat, string> = { fouls: 'Fouls', yellowCards: 'Gula kort', offsides: 'Offside', totalTackle: 'Tacklingar', throwIns: 'Inkast', goalKicks: 'Inspark' };

export interface ExpectedCount { stat: CountStat; home: number; away: number; league: { home: number; away: number }; }

/** What each team should end on in this match (scripts/offline_v2/test_match_counts.py and test_more_match_counts.py). */
export function expectedCounts(home: TeamHabits | null | undefined, away: TeamHabits | null | undefined): ExpectedCount[] {
  return (Object.keys(COUNT_NAMES) as CountStat[]).flatMap((stat) => {
    const [h, a] = [home?.nextCounts?.[stat], away?.nextCounts?.[stat]];
    return h && a ? [{ stat, home: Math.max(0.2, h.home + h.own + a.drawn), away: Math.max(0.2, h.away + a.own + h.drawn), league: { home: h.home, away: h.away } }] : [];
  });
}

/** The bettor's own break-even odds for a chance. */
export const fairOdds = (chance: number) => (chance <= 0.005 ? '—' : text(1 / chance, 2));
/** Chance of a shot on target before 15:00, from the chance in the whole match (scripts/offline_v2/test_player_early.py). Before the break did not hold. */
export const firstQuarter = (chance: number) => 1 - (1 - chance) ** 0.154;
/** Long odds in whole numbers: decimals would say more than we know. */
export const roughOdds = (chance: number) => (chance <= 0.005 ? '—' : text(1 / chance, chance < 0.1 ? 0 : 1));
export const share = (chance: number) => `${text(chance * 100, 0)} %`;

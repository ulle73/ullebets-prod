import type { StakeChoice, Staking } from './stake-rules';

export type CountStat = 'totalShots' | 'shotsOnGoal' | 'cornerKicks';
export type CountWindow = '3d' | '2d' | '1d' | '12h' | '2h' | '30m' | 'last';
export type CountStage = 'first' | CountWindow;

export type CountModel = 'count_model_v1' | 'average_218' | 'lineup_v1' | 'best_price_v1' | 'conditions_v1' | 'lock_v1' | 'style_leagues_v1';

export type Bookmaker = 'unibet' | 'bet365';
export const bookNames: Record<Bookmaker, string> = { unibet: 'Unibet', bet365: 'bet365' };
export const books = Object.keys(bookNames) as Bookmaker[];

export interface CountBet {
  /** Whose odds the bet was made at. Missing means Unibet. */ book?: Bookmaker;
  id: string; model: CountModel; matchKey: string; homeTeamKey: string | null; awayTeamKey: string | null; homeTeamName: string | null; awayTeamName: string | null; leagueName: string | null; startTime: string;
  stat: CountStat; stage: CountStage; window: CountWindow; scope: 'home' | 'away' | 'all'; side: 'over' | 'under'; line: number; odds: number; probability: number;
  ev: number; /** Our EV if we are only three quarters right. Only model 218 has it. */ safeEv?: number | null; expected: number; marketExpected: number; placedAt: string; minutesBefore: number;
  status: 'open' | 'waiting' | 'won' | 'lost'; actual: number | null; profit: number | null; closingOdds: number | null;
  /** Units on the bet, when a stake rule is chosen or the model has its own. profit holds it. */ stake?: number;
  /** bet365 had moved its line. odds: what the new line says ours would have paid. */ closingMoved?: { line: number; odds: number } | null;
}

/** A bet that is still worth something if we are a quarter wrong, or not. */
export type Strength = 'safe' | 'weak';
export const strengthNames: Record<Strength, string> = { safe: 'Säkrare', weak: 'Svagt' };
export const strengthOf = (bet: Pick<CountBet, 'safeEv'>): Strength | null => (bet.safeEv == null ? null : bet.safeEv > 0 ? 'safe' : 'weak');

/** How the odds we took stood against the last ones before kickoff. near: the two differ by at most NEAR_CLOSE, which is one or two steps in the bookmaker's own list of odds. */
export type CloseSide = 'better' | 'near' | 'same' | 'worse';
export const closeSides: CloseSide[] = ['better', 'near', 'same', 'worse'];
export const closeNames: Record<CloseSide, string> = { better: 'bättre', near: 'typ samma', same: 'lika', worse: 'sämre' };
/** The same as in read_api/count_bets.py. */
export const NEAR_CLOSE = 0.03;
export function closeSide(gain: number): CloseSide {
  if (gain === 0) return 'same';
  return Math.abs(gain) <= NEAR_CLOSE ? 'near' : gain > 0 ? 'better' : 'worse';
}

export interface CountSummary {
  closeSplit?: Record<CloseSide, number>;
  closed: number; beatClose: number; closeGain: number | null; /** Only when the stakes differ: what the better odds add up to in units. */ closeTotal?: number;
  bets: number; settled: number; won: number; expectedEv: number | null; roi: number | null; profit: number | null; low: number | null; high: number | null;
}

export interface CountCell extends CountSummary { stat: CountStat; stage: CountStage; weight: number | null; trainedMatches: number | null; }

export interface ClosingTip extends Pick<CountBet, 'id' | 'matchKey' | 'homeTeamName' | 'awayTeamName' | 'startTime' | 'stat' | 'scope' | 'side' | 'line' | 'odds' | 'minutesBefore' | 'closingOdds' | 'profit'> {
  status: 'open' | 'waiting' | 'beat' | 'same' | 'worse' | 'missing';
  /** How far the bookmaker's count is expected to move, as a logarithm. */
  move?: number | null;
}

/** Tips from the closing model: how often our odds were better, equal or worse than the last ones. */
export interface ClosingRecord { stat: CountStat; beat: number; same: number; worse: number; gain: number | null; }
export interface ClosingStat extends ClosingRecord { tips: number; pending: number; missing: number; roi: number | null; }

/** total: how much better our odds were than the closing ones up to and with this tip, added up. 0.05 is five percent. */
export interface ClosingPoint { at: string; total: number }

/** Test S1 in docs/research/STANGNING.md. Every tip used only matches played before it. */
export const closingTest: ClosingRecord[] = [
  { stat: 'totalShots', beat: 37, same: 4, worse: 28, gain: 0.024 },
  { stat: 'shotsOnGoal', beat: 32, same: 3, worse: 22, gain: 0.030 },
  { stat: 'cornerKicks', beat: 102, same: 11, worse: 38, gain: 0.037 },
];

/** Both models on the prices both have judged. */
export interface CountComparison { matches: number; prices: number; models: (CountSummary & { model: CountModel })[]; }

/** One pretend crown on 218 knowing more than the price. It is a proof when the highest amount reaches the limit. */
export interface ProofPart { matches: number; amount: number; highest: number; }
export interface CountProof { measuredAt: string; begin: string; limit: number; results: ProofPart; move: ProofPart & { alarm: boolean }; }

export interface CountBetsResponse {
  comparison: CountComparison; proof?: CountProof | null; strength?: Record<Strength, CountSummary>;
  closing: { stats: ClosingStat[]; tips: ClosingTip[]; /** stat: the kind of bet the points are about, null for all. Missing in answers cached before it was added. */ curve?: { stat: CountStat | null; points: ClosingPoint[] } };
  generatedAt: string; model: { trainedAt: string } | null; summary: CountSummary; counts: { pending: number; settled: number }; staking?: Staking;
  curve: { at: string; profit: number; expected: number; /** How much more our odds have paid than the last ones, added up. */ closing?: number }[]; cells: CountCell[]; bets: CountBet[]; hasMore: boolean;
}

/** Paper bets at bet365, over and under. They have an answer of their own and are never added to those at Unibet. */
export interface Bet365Response {
  generatedAt: string; summary: CountSummary; sides: Record<CountBet['side'], CountSummary>; curve?: CountBetsResponse['curve']; counts: { pending: number; settled: number }; staking?: Staking; bets: CountBet[]; hasMore: boolean;
}

/** One side of a line at both bookmakers. best is missing when only one of them sells it, or both pay the same. */
export interface BookPrice { unibet: number | null; bet365: number | null; best: Bookmaker | null; }
export interface ComparedLine { stat: CountStat; scope: CountBet['scope']; line: number; over: BookPrice; under: BookPrice; }
export interface ComparedMatch extends Pick<CountBet, 'matchKey' | 'homeTeamKey' | 'awayTeamKey' | 'homeTeamName' | 'awayTeamName' | 'leagueName' | 'startTime'> { readAt: string; lines: ComparedLine[]; }
/** unibet and bet365 count the lines where that one paid most. ratio: bet365's odds against Unibet's on average, less one. */
export interface ComparedSide { lines: number; matches: number; unibet: number; bet365: number; ratio: number | null; }
export interface ComparedStat {
  stat: CountStat; sides: Record<CountBet['side'], ComparedSide>;
  /** In how many matches each one's count lay nearest the result, and how far off it was on average. */
  nearest: { matches: number; unibet: number; bet365: number; miss: Record<Bookmaker, number> | null };
}
export interface CompareResponse { generatedAt: string; graded: number; needed: number; table: ComparedStat[]; matches: ComparedMatch[]; }

/** A bet where one bookmaker pays more than the other thinks it is worth. No forecast of ours is behind it. */
export interface DisagreementBet extends Omit<CountBet, 'model' | 'expected' | 'marketExpected' | 'safeEv'> {
  book: Bookmaker; /** Whose odds say what the bet is worth. */ against: Bookmaker | 'pinnacle'; /** What the other one's odds would be without its fee. */ fairOdds: number; otherOdds: number;
  /** null when they have no opinion on the line. */ agrees218: boolean | null; agreesPinnacle: boolean | null;
  /** From a league followed for corners only. It has no match page. */ cornerLeague: boolean;
}
export type DisagreementGroup = Bookmaker | 'with218' | 'without218' | 'withPinnacle' | 'withoutPinnacle' | 'oldLeagues' | 'cornerLeagues';
/** Who decides what a bet is worth: Unibet and bet365 each other, or Pinnacle both of them. */
export type Judge = 'each' | 'pinnacle';
/** judged: matches where both bookmakers' odds have been set against each other, with or without a bet. */
export interface DisagreementResponse {
  generatedAt: string; needed: number; judged: number; summary: CountSummary; groups: Record<DisagreementGroup, CountSummary>; curve: CountBetsResponse['curve'];
  counts: { pending: number; settled: number }; staking?: Staking; bets: DisagreementBet[]; hasMore: boolean;
}

/** A bet by 218 at the bookmaker that paid most. otherOdds: the same bet at the other one, null when it did not sell it. */
export interface BestPriceBet extends CountBet { book: Bookmaker; otherOdds: number | null; /** Added afterwards on stored odds. */ placedLate: boolean; }
/** late: how many of the bets were added afterwards. They never count towards needed. sameBets: the bets both sold, at the best odds and at the other one's. gain: how much higher the best odds were on average. */
export interface BestPriceResponse {
  generatedAt: string; needed: number; matches: number; summary: CountSummary; late: { bets: number; settled: number }; books: Record<Bookmaker, CountSummary>;
  sameBets: { best: CountSummary; other: CountSummary; gain: number | null }; curve: CountBetsResponse['curve'];
  counts: { pending: number; settled: number }; staking?: Staking; bets: BestPriceBet[]; hasMore: boolean;
}

type BySide<T> = Record<'home' | 'away', T>;
/** A bet by 218 once it knows the weather and whether a team has a new coach. Every change is a share: 0.03 is three percent more. */
export interface ConditionsBet extends CountBet {
  book: Bookmaker; placedLate: boolean; /** 218 made the same bet on the same odds without knowing. */ same218: boolean;
  /** Wind in km/h and rain in mm over the hour of kickoff and the two after it. */ weather: { wind: number; rain: number; change: number };
  /** home and away: the new coach and how many matches the team has played since, null when the coach is not new. */
  coach: { change: BySide<number> } & BySide<{ name: string; matches: number } | null>;
}
/** nearer: in how many graded matches our count was better than that of 218. with218: the bets of 218 on exactly the same odds. */
export interface ConditionsResponse {
  generatedAt: string; needed: number; matches: number; newCoaches: number; summary: CountSummary; with218: CountSummary; late: { bets: number; settled: number };
  nearer: { stat: CountStat; matches: number; better: number }[]; curve: CountBetsResponse['curve']; counts: { pending: number; settled: number }; staking?: Staking; bets: ConditionsBet[]; hasMore: boolean;
}

/** A first bet, and the other side when it could be bought with a safe profit. profit counts both. Stakes and profits are in units, with one on the first bet. */
export interface LockBet extends CountBet {
  book: Bookmaker; placedLate: boolean; /** What the first bet gave by itself. */ alone: number | null;
  /** What the other side must pay on the same line. null once it is locked or graded. */ needs: { side: CountBet['side']; odds: number } | null;
  lock: { book: Bookmaker; side: CountBet['side']; line: number; odds: number; stake: number; profit: number; minutesBefore: number } | null;
}
/** summary: every bet, locked or not. split: the locked ones and the others by themselves. alone: the same bets without locks. worth: by the last odds before kickoff, without the margin. */
export interface LockResponse {
  generatedAt: string; needed: number; summary: CountSummary; alone: CountSummary; /** Missing in answers cached before it was added. */ split?: Record<'locked' | 'unlocked', CountSummary>; locked: { bets: number; settled: number; profit: number | null }; late: { bets: number; settled: number };
  worth: { bets: number; locked: number | null; alone: number | null }; curve: CountBetsResponse['curve']; counts: { pending: number; settled: number }; staking?: Staking; bets: LockBet[]; hasMore: boolean;
}

/** A bet by 218 once it knows who starts. change: what the line-ups did to each team's expected count, 0.03 is three percent more. */
export interface LineupBet extends CountBet {
  change: Record<'home' | 'away', number>; /** Regular starters who do not start. */ absent: Record<'home' | 'away', string[]>;
  /** 218 made the same bet on the same odds without knowing the line-ups. */ same218: boolean;
}
/** matches: how many it has judged. unknown: those where a team has too few earlier line-ups. with218: the bets of 218 on exactly the same odds. */
export interface LineupBetsResponse {
  generatedAt: string; needed: number; matches: number; unknown: number; summary: CountSummary; with218: CountSummary; curve: CountBetsResponse['curve'];
  counts: { pending: number; settled: number }; staking?: Staking; bets: LineupBet[]; hasMore: boolean;
}

/** A bet our forecast and the comparison of bookmakers both took. from: the model whose bet it is. agrees: the earlier bet, maybe on another line and at another bookmaker. */
export type AgreementSource = 'average_218' | 'bet365' | 'bestPrice' | 'lineups' | 'conditions' | 'disagreement' | 'pinnacle';
export interface AgreementBet extends Omit<CountBet, 'model' | 'expected' | 'marketExpected'> {
  expected: number | null; marketExpected: number | null; book: Bookmaker; from: AgreementSource; cornerLeague: boolean;
  agrees: { from: AgreementSource; book: Bookmaker; line: number; odds: number };
}
export interface AgreementResponse {
  generatedAt: string; needed: number; summary: CountSummary; books: Record<Bookmaker, CountSummary>; curve: CountBetsResponse['curve'];
  counts: { pending: number; settled: number }; staking?: Staking; bets: AgreementBet[]; hasMore: boolean;
}

/** A bet at bet365 on a line that stood still while its goal odds moved. worth: what it was worth by Unibet's last odds, null before the grading or when Unibet did not sell the line. */
export interface StandingBet extends Omit<CountBet, 'model'> {
  book: 'bet365'; since: string; stoodHours: number; goalsBefore: { home: number; away: number }; goalsNow: { home: number; away: number }; worth: number | null;
}
export interface StandingResponse {
  generatedAt: string; needed: number; summary: CountSummary; worth: { bets: number; average: number | null }; sides: Record<'over' | 'under', CountSummary>; curve: CountBetsResponse['curve'];
  counts: { pending: number; settled: number }; staking?: Staking; bets: StandingBet[]; hasMore: boolean;
}

/** The four tests of the copy of a tipster. A bet can be in A and B at once. */
export const tipsterTests = ['A', 'B', 'C', 'D'] as const;
export type TipsterTestName = (typeof tipsterTests)[number];
export interface TipsterBet extends Omit<CountBet, 'model'> { book: Bookmaker; tests: TipsterTestName[]; placedLate: boolean; }
/** value: odds times chance, the least it takes. next: how many graded bets the next answer needs, null when there is no more to come. */
export interface TipsterTest {
  test: TipsterTestName; book: Bookmaker; stat: CountStat; value: number; needed: number; summary: CountSummary;
  verdict: { status: 'early' | 'yes' | 'no' | 'open'; bets: number | null; roi: number | null; error: number | null; next: number | null };
}
/** all: every line at bet365 the copy counted on, as if it had played them all. */
export interface TipsterResponse {
  generatedAt: string; begin: string; until: string; sure: number; summary: CountSummary; tests: TipsterTest[]; all: CountSummary; curve: CountBetsResponse['curve'];
  counts: { pending: number; settled: number }; staking?: Staking; bets: TipsterBet[]; hasMore: boolean;
}

/** A bet on goals or Asian corners at bet365 with Pinnacle as the judge. half: both teams in the first half, corners only. score: what was counted, corners for a corner bet. line: for a handicap always the home team's. status returned: the money came back. worth: by Pinnacle's last odds, null when they are not known. */
export interface GoalBet extends Omit<CountBet, 'model' | 'stat' | 'scope' | 'side' | 'status' | 'expected' | 'marketExpected' | 'safeEv' | 'closingMoved'> {
  stat: 'goals' | 'cornerKicks' | 'totalShots' | 'shotsOnGoal'; book: 'bet365'; against: 'pinnacle'; scope: 'all' | 'half' | 'home' | 'away' | 'handicap' | 'result'; side: 'over' | 'under' | 'home' | 'away' | 'draw';
  status: 'open' | 'waiting' | 'won' | 'lost' | 'returned'; fairOdds: number; /** Nothing when Pinnacle does not sell the line. */ otherOdds: number | null; score: { home: number; away: number } | null; worth: number | null; /** It has no match page. */ cornerLeague: boolean;
  /** Only for the model that stakes by value itself. flat is the same bet with one unit. fairOdds is then the model's own. */
  flat?: number | null; pinnacleOdds?: number;
  /** Only for the model that weighs the form of the teams in: how many corners each expects in what the bet is about. ours is empty when a team plays once more before the match. fairOdds is then the model's own. */
  corners?: { pinnacle: number; ours: number | null; both: number; /** Of both, in the half the bet is about. */ half?: number };
  /** Only for the model on shots: how many bet365's own lines, the form of the teams and both expect in what the bet is about. worth is then by bet365's last odds, and closingMoved is there when it had moved its line. */
  shots?: { bet365: number; ours: number; both: number }; closingMoved?: { line: number; odds: number } | null;
  /** Only for the model that bets on each half. scope then says whose corners, and score is that half's. */
  half?: 'first' | 'second';
}
/** judged: compared matches, also those without a bet. returned: graded bets that gave the money back. */
export interface GoalBetsResponse {
  generatedAt: string; needed: number; judged: number; summary: CountSummary; returned: number; worth: { bets: number; average: number | null };
  markets: Partial<Record<'total' | 'team' | 'half' | 'second' | 'handicap' | 'result', CountSummary>>; curve: CountBetsResponse['curve']; counts: { pending: number; settled: number }; staking?: Staking; bets: GoalBet[]; hasMore: boolean;
  /** Only for the goals read from OddsPapi: the bets it takes before Pinnacle's last odds are read as an answer. */
  firstRead?: number;
  /** How much of the chance is Pinnacle's, the rest being bet365's, and how many matches that is learned from. new: those since the start. */
  learned?: { pinnacle: number; level: number; matches: number; new: number };
}

/** One bet of Dagens spel. model: whose number it is. expected: what that model counts on in what the bet is about. latest: the same bookmaker's odds in a later reading, null when there is none or the line is gone. worth: by the last odds of the bookmaker, without its fee. */
export interface DailyBet extends Omit<GoalBet, 'book' | 'against' | 'corners' | 'shots'> {
  book: Bookmaker; model: 'teamShots' | 'teamTargets' | 'teamCorners' | 'cornerHalves'; expected: number; latest: { at: string; odds: number } | null; eventUrl: string | null;
}
/** One list with one result. looks: after how many graded bets it is read. verdict.next: the next of them. */
export interface DailyResponse {
  generatedAt: string; looks: number[]; verdict: LeaderVerdict & { next: number | null }; summary: CountSummary; worth: { bets: number; average: number | null };
  stats: Record<CountStat, CountSummary>; books: Record<Bookmaker, CountSummary>; /** corners: the leagues followed for corners only. Missing in answers cached before it was added. */ leagues?: Record<'ordinary' | 'corners', CountSummary>;
  curve: CountBetsResponse['curve']; counts: { pending: number; settled: number }; staking?: Staking; bets: DailyBet[]; hasMore: boolean;
}

/** Shots on target at Unibet in two leagues 218 does not know. judged: matches with a decision, also those without a bet. */
export interface StyleBet extends CountBet { leagueKey: string; }
export interface StyleResponse {
  generatedAt: string; needed: number; judged: number; summary: CountSummary; leagues: (CountSummary & { key: string; name: string })[]; curve: CountBetsResponse['curve'];
  counts: { pending: number; settled: number }; staking?: Staking; bets: StyleBet[]; hasMore: boolean;
}

export interface LeaderResult { bets: number; settled: number; won: number; profit: number | null; roi: number | null; }
export interface LeaderWorth { bets: number; average: number | null; spread: number | null; }
/** bets: how many graded bets the verdict was read on, null before the first reading. */
export interface LeaderVerdict { status: 'early' | 'promising' | 'even' | 'drop'; bets: number | null; }
/** worth: what the bets were worth by the last odds without the fee, and how uncertain that is. since: the same from the common start on, which alone decides verdict and place. place: null with too few bets. Both are null when only the safer bets are shown. */
/** Our odds against the last ones, the bookmaker's fee still in them. total: all the bets added up, in units. */
export interface LeaderClose { bets: number; beat: number; total: number | null; average: number | null; }
export interface LeaderboardModel extends LeaderResult {
  /** Missing in answers cached before it was added. */ close?: LeaderClose;
  model: 'average_218' | 'count_model_v1' | 'bet365' | 'bestPrice' | 'disagreement' | 'pinnacle' | 'lineups' | 'conditions' | 'locks' | 'agreement' | 'standing' | 'style' | 'goals' | 'asianCorners' | 'cornerLines' | 'freshGoals' | 'freshCorners' | 'teamCorners' | 'cornerHalves' | 'teamShots' | 'teamTargets' | 'adaptive' | 'tipsterA' | 'tipsterB' | 'tipsterC' | 'tipsterD'; place: number | null;
  worth: LeaderWorth; since: LeaderWorth & { settled: number }; verdict: LeaderVerdict | null; books: Record<Bookmaker, LeaderResult>;
  stakes: Record<'profit' | 'worth', StakeComparison>;
  /** With a stake rule chosen. flat: the same bets with one unit on each. */ staking?: Staking & { flat: { profit: number | null; roi: number | null } };
}
/** The same graded bets with one unit on each and with more on those worth more. flat and value are per unit staked. */
export interface StakeComparison { bets: number; staked: number; flat: number | null; value: number | null; z: number | null; }
export interface LeaderboardResponse {
  generatedAt: string; begin: string; looks: number[]; placed: number;
  /** One unit for every per of value, at most most. all: every model but those that borrow their bets. verdict: all models together, on matches from from on. */
  stakes: { from: string; needed: number; per: number; most: number; all: Record<'profit' | 'worth', StakeComparison>; verdict: { status: 'early' | 'better' | 'even' | 'worse'; bets: number } | null };
  models: LeaderboardModel[];
}

/** Odds from the first number up to, but not including, the second. The last one includes 4. */
export type OddsSpan = 'low' | 'middle' | 'high';
export const spanNames: Record<OddsSpan, string> = { low: '1,50–2', middle: '2–3', high: '3–4' };
export const spans = Object.keys(spanNames) as OddsSpan[];

/** A line 218 found worth playing. main is the best one, the bet that counts. */
export interface PlusLine extends CountBet { main: boolean; span: OddsSpan; }
/** matches and chance count graded lines only. */
export interface PlusGroup extends CountSummary { matches: number; chance: number | null; }
export interface PlusResponse {
  generatedAt: string; all: PlusGroup; main: PlusGroup; spans: Record<OddsSpan, PlusGroup>; counts: { pending: number; settled: number }; staking?: Staking; lines: PlusLine[]; hasMore: boolean;
}

export const modelNames: Record<CountModel, string> = { count_model_v1: 'Dagens modell', average_218: 'Modell 218', lineup_v1: 'Elvamodellen', best_price_v1: 'Bästa pris', conditions_v1: 'Väder och tränare', lock_v1: 'Lås om oddset rör sig', style_leagues_v1: 'Skottland och Portugal' };
/** 218 is the standard model, so it always comes first. */
export const modelOrder: CountModel[] = ['average_218', 'count_model_v1'];
export const modelOptions = modelOrder.map((model): [CountModel, string] => [model, modelNames[model]]);
export const statNames: Record<CountStat, string> = { totalShots: 'Skott', shotsOnGoal: 'Skott på mål', cornerKicks: 'Hörnor' };
/** What the models bet on. goals: goals, handicap and 1X2, which no list of counts has. */
export type LeaderStat = CountStat | 'goals';
export const leaderStats: Record<LeaderStat, string> = { ...statNames, goals: 'Mål' };
/** Which bets the table of all models is about. */
export interface LeaderChoice { safe: boolean; stat: LeaderStat | null; book: Bookmaker | null; stakes: StakeChoice | null }
export const stageNames: Record<CountStage, string> = {
  first: 'Första oddset', '3d': '3 dagar före', '2d': '2 dagar före', '1d': '1 dag före', '12h': '12 timmar före', '2h': '2 timmar före', '30m': '30 minuter före', last: 'Sista oddset',
};
export const stages = Object.keys(stageNames) as CountStage[];

export const bookOf = (bet: Pick<CountBet, 'book'>): Bookmaker => bet.book ?? 'unibet';
/** Whose count stands beside ours. Two models read it off both bookmakers' odds. */
export const marketName = (bet: Pick<CountBet, 'book' | 'model'>): string => (bet.model === 'best_price_v1' || bet.model === 'conditions_v1' ? 'Bolagen' : bookNames[bookOf(bet)]);

export function before(minutes: number): string {
  if (minutes < 90) return `${minutes} min före`;
  return `${Math.round(minutes / 60)} tim före`;
}

const number = (value: number, digits: number) => value.toLocaleString('sv-SE', { minimumFractionDigits: digits, maximumFractionDigits: digits });
/** No sign on what rounds to nothing. */
const signed = (value: number, text: string) => `${!/[1-9]/.test(text) ? '' : value > 0 ? '+' : '−'}${text}`;

export const count = (value: number) => number(value, 1);
export const odds = (value: number) => number(value, 2);
export const percent = (value: number | null) => (value === null ? '—' : signed(value, `${number(Math.abs(value) * 100, 1)} %`));
export const units = (value: number | null) => (value === null ? '—' : signed(value, `${number(Math.abs(value), 2)} u`));

export function when(iso: string): string {
  return new Date(iso).toLocaleString('sv-SE', { timeZone: 'Europe/Stockholm', weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
}

export function dayName(iso: string, now = new Date()): string {
  const day = (date: Date) => date.toLocaleDateString('sv-SE', { timeZone: 'Europe/Stockholm' });
  const value = new Date(iso);
  if (day(value) === day(now)) return 'I dag';
  if (day(value) === day(new Date(now.getTime() + 86_400_000))) return 'I morgon';
  if (day(value) === day(new Date(now.getTime() - 86_400_000))) return 'I går';
  const text = value.toLocaleDateString('sv-SE', { timeZone: 'Europe/Stockholm', weekday: 'long', day: 'numeric', month: 'long' });
  return `${text[0]?.toLocaleUpperCase('sv-SE') ?? ''}${text.slice(1)}`;
}

/** One bet is one statistic in a match. It is often placed several times before kickoff, and by both models. The match list counts the same way. */
export function betCount(bets: CountBet[]): string {
  const kinds = new Set(bets.map((bet) => bet.stat)).size;
  return `${kinds} spel på papper${bets.length > kinds ? `, ${kinds > 1 ? 'lagda' : 'lagt'} ${bets.length} gånger` : ''}`;
}

export const byBook = (bets: CountBet[]): Record<Bookmaker, CountBet[]> => ({
  unibet: bets.filter((bet) => bookOf(bet) === 'unibet'), bet365: bets.filter((bet) => bookOf(bet) === 'bet365'),
});

/** Bets of several bookmakers as one list, earliest kickoff first. A list that was cut short sets the end, so that a match never looks as if one of them had no bet on it. */
export function upcoming(answers: { bets: CountBet[]; hasMore: boolean }[]): CountBet[] {
  const end = answers.filter((answer) => answer.hasMore).map((answer) => answer.bets.at(-1)?.startTime ?? '').sort()[0];
  return answers.flatMap((answer) => answer.bets).filter((bet) => end === undefined || bet.startTime <= end)
    .sort((a, b) => a.startTime.localeCompare(b.startTime) || a.matchKey.localeCompare(b.matchKey));
}

/** Graded bets of several bookmakers as one list, latest kickoff first. A list that was cut short sets the end here as well. */
export function graded(answers: { bets: CountBet[]; hasMore: boolean }[]): CountBet[] {
  const end = answers.filter((answer) => answer.hasMore).map((answer) => answer.bets.at(-1)?.startTime ?? '').sort().at(-1);
  return answers.flatMap((answer) => answer.bets).filter((bet) => end === undefined || bet.startTime >= end)
    .sort((a, b) => b.startTime.localeCompare(a.startTime) || a.matchKey.localeCompare(b.matchKey));
}

/** Keeps the order the bets arrive in. */
export function groupBy<T>(rows: T[], key: (row: T) => string): [string, T[]][] {
  const groups = new Map<string, T[]>();
  for (const row of rows) groups.set(key(row), [...(groups.get(key(row)) ?? []), row]);
  return [...groups];
}

type Picked = Pick<CountBet, 'side' | 'line' | 'stat' | 'scope' | 'homeTeamName' | 'awayTeamName'>;

export const pick = (bet: Picked) => `${bet.side === 'over' ? 'Över' : 'Under'} ${bet.line.toLocaleString('sv-SE')} ${statNames[bet.stat].toLowerCase()}`;

export function betTitle(bet: Picked): string {
  const target = bet.scope === 'all' ? 'hela matchen' : (bet.scope === 'home' ? bet.homeTeamName : bet.awayTeamName) ?? 'laget';
  return `${pick(bet)} · ${target}`;
}

/** The bet in words. A team that starts behind has a plus: "Arsenal +0,5". */
const counted = { goals: 'mål', cornerKicks: 'hörnor', totalShots: 'skott', shotsOnGoal: 'skott på mål' };
export const halfNames = { first: 'Första halvlek', second: 'Andra halvlek' };
export function goalPick(bet: Pick<GoalBet, 'stat' | 'scope' | 'side' | 'line' | 'homeTeamName' | 'awayTeamName' | 'half'>): string {
  const team = (side: 'home' | 'away') => (side === 'home' ? bet.homeTeamName : bet.awayTeamName) ?? (side === 'home' ? 'Hemmalaget' : 'Bortalaget');
  if (bet.side === 'draw') return 'Oavgjort';
  if (bet.side === 'home' || bet.side === 'away') {
    if (bet.scope === 'result') return `${team(bet.side)} vinner`;
    const line = bet.side === 'home' ? bet.line : -bet.line;
    return `${team(bet.side)} ${line > 0 ? '+' : line < 0 ? '−' : ''}${Math.abs(line).toLocaleString('sv-SE')}${bet.stat === 'cornerKicks' ? ' hörnor' : ''}`;
  }
  const words = `${bet.side === 'over' ? 'Över' : 'Under'} ${bet.line.toLocaleString('sv-SE')} ${counted[bet.stat]}`;
  if (bet.scope === 'half') return `${words} i första halvlek`;
  return `${words}${bet.scope === 'home' || bet.scope === 'away' ? ` av ${team(bet.scope)}` : ''}${bet.half ? ` i ${halfNames[bet.half].toLowerCase()}` : ''}`;
}
export const goalOutcome = (score: { home: number; away: number }) => `${score.home}–${score.away}`;

export const matchName = (bet: Pick<CountBet, 'homeTeamName' | 'awayTeamName'>) => `${bet.homeTeamName ?? 'Hemmalag'} – ${bet.awayTeamName ?? 'Bortalag'}`;
export const outcome = (bet: Pick<CountBet, 'actual' | 'stat'>) => `${bet.actual} ${bet.stat === 'cornerKicks' ? (bet.actual === 1 ? 'hörna' : 'hörnor') : statNames[bet.stat].toLowerCase()}`;

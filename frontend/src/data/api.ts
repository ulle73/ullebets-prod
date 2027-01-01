import type { StakeChoice } from '../domain/stake-rules';
import type { HabitsResponse } from '../domain/habits';
import type { RichLeagueResponse, RichMatchDetailResponse, RichTeamResponse } from '../domain/drilldown-types';
import type { AgreementResponse, Bet365Response, BestPriceResponse, CompareResponse, ConditionsResponse, CountBetsResponse, CountModel, CountStage, CountStat, DailyResponse, DisagreementResponse, GoalBetsResponse, Judge, LeaderboardResponse, LeaderChoice, LineupBetsResponse, LockResponse, OddsSpan, PlusResponse, StandingResponse, StyleResponse, TipsterResponse, TipsterTestName } from '../domain/count-bets';
import type { RefereeRow } from '../domain/lineup';
import type { MatchPrices } from '../domain/prices';
import type { AutoResponse, DashboardResponse, ForecastPoint, FormulaPerformanceResponse, MatchesResponse, MatchupEvaluationResponse, ModelResponse, ResultsResponse, ScheduleResponse, SystemResponse } from '../domain/types';
import { noteAge } from './freshness';

type QueryValue = string | number | boolean | null | undefined;
export type ApiQuery = Record<string, QueryValue>;
export interface AutoQuery extends ApiQuery { limit?:number;offset?:number;status?:string;league?:string;stat?:string;period?:string;scope?:string;direction?:string;model?:string;policy?:string;checkpoint?:string;date?:string; }
export interface ResultsQuery extends ApiQuery { limit?:number;offset?:number;status?:string;league?:string;stat?:string;period?:string;scope?:string;direction?:string;model?:string;policy?:string;checkpoint?:string; }
export interface FormulaPerformanceQuery extends ApiQuery { limit?:number;offset?:number;formula?:string;family?:string;league?:string;stat?:string;period?:string;scope?:string;direction?:string;checkpoint?:string;status?:string;mode?:'positive_ev'|'all_scores'; }
export interface MatchupEvaluationQuery extends ApiQuery { dateFrom?:string;dateTo?:string;league?:string;stat?:string;period?:string;scope?:string; }

export function buildApiUrl(path:string,query:ApiQuery={}):string{const params=new URLSearchParams();for(const[key,value]of Object.entries(query)){if(value===undefined||value===null||value==='')continue;params.set(key,String(value));}const suffix=params.toString();return `/api/v1${path}${suffix?`?${suffix}`:''}`;}
async function getJson<T>(url:string,signal?:AbortSignal):Promise<T>{const init:RequestInit={method:'GET',headers:{Accept:'application/json'}};if(signal)init.signal=signal;const response=await fetch(url,init);if(!response.ok)throw new Error(`Read API returned ${response.status}`);const answer=await response.json() as T;noteAge(response,answer);return answer;}
export function fetchDashboard(date?:string,signal?:AbortSignal):Promise<DashboardResponse>{return getJson(buildApiUrl('/dashboard',{date}),signal);}
export function fetchMatches(matchKeys:string[],signal?:AbortSignal):Promise<MatchesResponse>{const keys=Array.from(new Set(matchKeys.filter(Boolean))).join(',');return getJson(buildApiUrl('/matches',{keys}),signal);}
export function fetchMatchDetail(matchKey:string,signal?:AbortSignal):Promise<RichMatchDetailResponse>{return getJson(buildApiUrl(`/matches/${encodeURIComponent(matchKey)}`),signal);}
export function fetchForecasts(matchKey:string,signal?:AbortSignal):Promise<{matchKey:string;points:ForecastPoint[]}>{return getJson(buildApiUrl(`/forecasts/${encodeURIComponent(matchKey)}`),signal);}
export function fetchMatchPrices(matchKey:string,signal?:AbortSignal):Promise<MatchPrices>{return getJson(buildApiUrl(`/prices/${encodeURIComponent(matchKey)}`),signal);}
export function fetchLeague(leagueKey:string,signal?:AbortSignal):Promise<RichLeagueResponse>{return getJson(buildApiUrl(`/leagues/${encodeURIComponent(leagueKey)}`),signal);}
export function fetchAuto(query:AutoQuery={},signal?:AbortSignal):Promise<AutoResponse>{return getJson(buildApiUrl('/auto',query),signal);}
export function fetchResults(query:ResultsQuery={},signal?:AbortSignal):Promise<ResultsResponse>{return getJson(buildApiUrl('/results',query),signal);}
export function fetchTeam(teamKey:string,signal?:AbortSignal):Promise<RichTeamResponse>{return getJson(buildApiUrl(`/teams/${encodeURIComponent(teamKey)}`),signal);}
export interface CountBetsQuery extends ApiQuery { stakes?:StakeChoice|null;stat:CountStat|null;stage?:CountStage|null;status?:'pending'|'settled';match?:string;model?:CountModel|'all';/** Only bets labelled safer. */ safe?:1|null;/** The first bet on each match and type only. */ once?:1|null;limit:number; }
export function fetchCountBets(query:CountBetsQuery,signal?:AbortSignal):Promise<CountBetsResponse>{return getJson(buildApiUrl('/bets',query),signal);}
export interface Bet365Query extends ApiQuery { stakes?:StakeChoice|null;stat:CountStat|null;status?:'pending'|'settled';match?:string;safe?:1|null;limit:number; }
export function fetchBet365Bets(query:Bet365Query,signal?:AbortSignal):Promise<Bet365Response>{return getJson(buildApiUrl('/bets/bet365',query),signal);}
export function fetchComparison(signal?:AbortSignal):Promise<CompareResponse>{return getJson(buildApiUrl('/bets/compare'),signal);}
export function fetchDisagreement(judge:Judge,query:Bet365Query,signal?:AbortSignal):Promise<DisagreementResponse>{return getJson(buildApiUrl(judge==='pinnacle'?'/bets/pinnacle':'/bets/disagreement',query),signal);}
export function fetchBestPrice(query:Bet365Query,signal?:AbortSignal):Promise<BestPriceResponse>{return getJson(buildApiUrl('/bets/best-price',query),signal);}
export function fetchConditions(query:Bet365Query,signal?:AbortSignal):Promise<ConditionsResponse>{return getJson(buildApiUrl('/bets/conditions',query),signal);}
export function fetchAgreement(query:Bet365Query,signal?:AbortSignal):Promise<AgreementResponse>{return getJson(buildApiUrl('/bets/agreement',query),signal);}
export function fetchStanding(query:Bet365Query,signal?:AbortSignal):Promise<StandingResponse>{return getJson(buildApiUrl('/bets/standing',query),signal);}
export interface TipsterQuery extends ApiQuery { stakes?:StakeChoice|null;test:TipsterTestName|null;status:'pending'|'settled';limit:number; }
export function fetchTipster(query:TipsterQuery,signal?:AbortSignal):Promise<TipsterResponse>{return getJson(buildApiUrl('/bets/tipster-copy',query),signal);}
export function fetchGoalBets(query:Bet365Query,signal?:AbortSignal):Promise<GoalBetsResponse>{return getJson(buildApiUrl('/bets/goals',query),signal);}
export function fetchAsianCorners(query:Bet365Query,signal?:AbortSignal):Promise<GoalBetsResponse>{return getJson(buildApiUrl('/bets/asian-corners',query),signal);}
export function fetchCornerLines(query:Bet365Query,signal?:AbortSignal):Promise<GoalBetsResponse>{return getJson(buildApiUrl('/bets/corner-lines',query),signal);}
export function fetchFreshCorners(query:Bet365Query,signal?:AbortSignal):Promise<GoalBetsResponse>{return getJson(buildApiUrl('/bets/fresh-corners',query),signal);}
export function fetchTeamCorners(query:Bet365Query,signal?:AbortSignal):Promise<GoalBetsResponse>{return getJson(buildApiUrl('/bets/team-corners',query),signal);}
export function fetchCornerHalves(query:Bet365Query,signal?:AbortSignal):Promise<GoalBetsResponse>{return getJson(buildApiUrl('/bets/corner-halves',query),signal);}
export function fetchTeamShots(query:Bet365Query,signal?:AbortSignal):Promise<GoalBetsResponse>{return getJson(buildApiUrl('/bets/team-shots',query),signal);}
export function fetchTeamTargets(query:Bet365Query,signal?:AbortSignal):Promise<GoalBetsResponse>{return getJson(buildApiUrl('/bets/team-targets',query),signal);}
export function fetchDaily(query:{status:'pending'|'settled';limit:number;stakes?:StakeChoice|null},signal?:AbortSignal):Promise<DailyResponse>{return getJson(buildApiUrl('/bets/daily',query),signal);}
export function fetchFreshGoals(query:Bet365Query,signal?:AbortSignal):Promise<GoalBetsResponse>{return getJson(buildApiUrl('/bets/fresh-goals',query),signal);}
export function fetchAdaptiveCorners(query:Bet365Query,signal?:AbortSignal):Promise<GoalBetsResponse>{return getJson(buildApiUrl('/bets/adaptive',query),signal);}
export function fetchStyle(query:Bet365Query,signal?:AbortSignal):Promise<StyleResponse>{return getJson(buildApiUrl('/bets/style',query),signal);}
export function fetchLocks(query:Bet365Query,signal?:AbortSignal):Promise<LockResponse>{return getJson(buildApiUrl('/bets/locks',query),signal);}
export function fetchLineupBets(query:Bet365Query,signal?:AbortSignal):Promise<LineupBetsResponse>{return getJson(buildApiUrl('/bets/lineups',query),signal);}
export function fetchLeaderboard({safe,stat,book,stakes}:LeaderChoice,signal?:AbortSignal):Promise<LeaderboardResponse>{return getJson(buildApiUrl('/bets/leaderboard',{safe:safe?1:null,stat,book,stakes}),signal);}
export interface PlusQuery extends ApiQuery { stat:CountStat|null;stage:CountStage|null;odds:OddsSpan|null;status:'pending'|'settled';limit:number; }
export function fetchPlusLines(query:PlusQuery,signal?:AbortSignal):Promise<PlusResponse>{return getJson(buildApiUrl('/plus',query),signal);}
export function fetchSchedule(signal?:AbortSignal):Promise<ScheduleResponse>{return getJson(buildApiUrl('/schedule'),signal);}
export function fetchReferees(signal?:AbortSignal):Promise<{referees:RefereeRow[]}>{return getJson(buildApiUrl('/referees'),signal);}
export function fetchHabits(signal?:AbortSignal):Promise<HabitsResponse>{return getJson(buildApiUrl('/habits'),signal);}
export function fetchModel(signal?:AbortSignal):Promise<ModelResponse>{return getJson(buildApiUrl('/model'),signal);}
export function fetchFormulaPerformance(query:FormulaPerformanceQuery={},signal?:AbortSignal):Promise<FormulaPerformanceResponse>{return getJson(buildApiUrl('/formula-performance',query),signal);}
export function fetchSystem(signal?:AbortSignal):Promise<SystemResponse>{return getJson(buildApiUrl('/system'),signal);}
export function fetchMatchupEvaluation(query:MatchupEvaluationQuery={},signal?:AbortSignal):Promise<MatchupEvaluationResponse>{return getJson(buildApiUrl('/matchups/evaluation',query),signal);}

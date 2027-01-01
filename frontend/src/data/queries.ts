import { keepPreviousData, queryOptions, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  fetchAuto,
  fetchAgreement, fetchAsianCorners, fetchBestPrice, fetchBet365Bets, fetchComparison, fetchConditions, fetchAdaptiveCorners, fetchCornerHalves, fetchCornerLines, fetchDisagreement, fetchFreshCorners, fetchFreshGoals, fetchGoalBets, fetchLeaderboard, fetchLineupBets, fetchLocks, fetchStanding, fetchStyle, fetchTipster, fetchTeamCorners, fetchTeamShots, fetchTeamTargets,
  fetchCountBets,
  fetchPlusLines,
  fetchDaily,
  fetchDashboard,
  fetchLeague,
  fetchFormulaPerformance,
  fetchHabits,
  fetchMatchDetail,
  fetchForecasts,
  fetchReferees,
  fetchMatchPrices,
  fetchMatchupEvaluation,
  fetchMatches,
  fetchModel,
  fetchResults, fetchSchedule,
  fetchSystem,
  fetchTeam,
  type AutoQuery,
  type Bet365Query,
  type CountBetsQuery,
  type PlusQuery,
  type FormulaPerformanceQuery,
  type TipsterQuery,
  type MatchupEvaluationQuery,
  type ResultsQuery,
} from './api';
import type { Judge, LeaderChoice } from '../domain/count-bets';
import type { StakeChoice } from '../domain/stake-rules';

export function localDateKey(now = new Date()): string {
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

export function useDashboard(date?: string, enabled = true) {
  return useQuery({
    queryKey: ['dashboard', date ?? 'product-today'],
    queryFn: ({ signal }) => fetchDashboard(date, signal),
    enabled,
    staleTime: 15_000,
  });
}

export function useMatchupEvaluation(query: MatchupEvaluationQuery = {}, enabled = true) {
  return useQuery({
    queryKey: ['matchup-evaluation', query],
    queryFn: ({ signal }) => fetchMatchupEvaluation(query, signal),
    enabled,
    placeholderData: keepPreviousData,
    staleTime: 30_000,
  });
}

export function useMatches(matchKeys: string[]) {
  return useQuery({
    queryKey: ['matches', matchKeys],
    queryFn: ({ signal }) => fetchMatches(matchKeys, signal),
    enabled: matchKeys.length > 0,
    staleTime: 30_000,
  });
}

export function useMatchDetail(matchKey?: string) {
  return useQuery({ ...matchDetailOptions(matchKey ?? ''), enabled: Boolean(matchKey) });
}

const matchDetailOptions = (matchId: string) => queryOptions({
  queryKey: ['match', matchId],
  queryFn: ({ signal }) => fetchMatchDetail(matchId, signal),
  staleTime: 15_000,
});

/** Starts loading a match when the user points at it, so it is usually ready on click. */
export function usePrefetchMatch() {
  const client = useQueryClient();
  return (matchId: string) => { void client.prefetchQuery(matchDetailOptions(matchId)); };
}

export function useLeague(leagueKey?: string) {
  return useQuery({
    queryKey: ['league', leagueKey],
    queryFn: ({ signal }) => fetchLeague(leagueKey!, signal),
    enabled: Boolean(leagueKey),
    staleTime: 60_000,
  });
}

export function useAuto(query: AutoQuery = {}) {
  return useQuery({
    queryKey: ['auto', query],
    queryFn: ({ signal }) => fetchAuto(query, signal),
    placeholderData: keepPreviousData,
    staleTime: 15_000,
  });
}

export function useResults(query: ResultsQuery = {}) {
  return useQuery({
    queryKey: ['results', query],
    queryFn: ({ signal }) => fetchResults(query, signal),
    placeholderData: keepPreviousData,
    staleTime: 30_000,
  });
}

export function useTeam(teamKey?: string) {
  return useQuery({
    queryKey: ['team', teamKey],
    queryFn: ({ signal }) => fetchTeam(teamKey!, signal),
    enabled: Boolean(teamKey),
    staleTime: 60_000,
  });
}

export function useSchedule() {
  return useQuery({
    queryKey: ['schedule'],
    queryFn: ({ signal }) => fetchSchedule(signal),
    staleTime: 30_000,
    refetchInterval: 60_000,
  });
}

/** Every team's habits and shooters. Rebuilt once a night. */
export function useReferees() {
  return useQuery({ queryKey: ['referees'], queryFn: ({ signal }) => fetchReferees(signal), staleTime: 30 * 60_000 });
}

export function useHabits() {
  return useQuery({ queryKey: ['habits'], queryFn: ({ signal }) => fetchHabits(signal), staleTime: 30 * 60_000 });
}

/** The older models' forecasts. Many rows and slow the first time, so they are only asked for where they are shown. */
export function useForecasts(matchKey: string | undefined, enabled = true) {
  return useQuery({ enabled: enabled && Boolean(matchKey), queryKey: ['forecasts', matchKey], queryFn: ({ signal }) => fetchForecasts(matchKey!, signal), staleTime: 5 * 60_000 });
}

/** Odds history, Unibet links and earlier matches. Only fetched when something on the page needs it. */
export function useMatchPrices(matchKey: string | undefined, enabled = true) {
  return useQuery({
    enabled: enabled && Boolean(matchKey),
    queryKey: ['match-prices', matchKey],
    queryFn: ({ signal }) => fetchMatchPrices(matchKey!, signal),
    staleTime: 5 * 60_000,
  });
}

export function useCountBets(query: CountBetsQuery, enabled = true) {
  return useQuery({
    enabled,
    queryKey: ['count-bets', query],
    queryFn: ({ signal }) => fetchCountBets(query, signal),
    placeholderData: keepPreviousData,
    staleTime: 30_000,
    refetchInterval: 60_000,
  });
}

export function useBet365Bets(query: Bet365Query, enabled = true) {
  return useQuery({ enabled, queryKey: ['bet365-bets', query], queryFn: ({ signal }) => fetchBet365Bets(query, signal), placeholderData: keepPreviousData, staleTime: 30_000, refetchInterval: 60_000 });
}

export function useComparison() {
  return useQuery({ queryKey: ['book-comparison'], queryFn: ({ signal }) => fetchComparison(signal), staleTime: 30_000, refetchInterval: 60_000 });
}

export function useDisagreement(judge: Judge, query: Bet365Query) {
  return useQuery({ queryKey: ['disagreement-bets', judge, query], queryFn: ({ signal }) => fetchDisagreement(judge, query, signal), placeholderData: keepPreviousData, staleTime: 30_000, refetchInterval: 60_000 });
}

export function useBestPrice(query: Bet365Query) {
  return useQuery({ queryKey: ['best-price-bets', query], queryFn: ({ signal }) => fetchBestPrice(query, signal), placeholderData: keepPreviousData, staleTime: 30_000, refetchInterval: 60_000 });
}

export function useLocks(query: Bet365Query) {
  return useQuery({ queryKey: ['lock-bets', query], queryFn: ({ signal }) => fetchLocks(query, signal), placeholderData: keepPreviousData, staleTime: 30_000, refetchInterval: 60_000 });
}

export function useConditions(query: Bet365Query) {
  return useQuery({ queryKey: ['conditions-bets', query], queryFn: ({ signal }) => fetchConditions(query, signal), placeholderData: keepPreviousData, staleTime: 30_000, refetchInterval: 60_000 });
}

export function useLeaderboard(choice: LeaderChoice) {
  return useQuery({ queryKey: ['leaderboard', choice], queryFn: ({ signal }) => fetchLeaderboard(choice, signal), staleTime: 30_000, refetchInterval: 60_000 });
}

export function useStanding(query: Bet365Query) {
  return useQuery({ queryKey: ['standing-bets', query], queryFn: ({ signal }) => fetchStanding(query, signal), placeholderData: keepPreviousData, staleTime: 30_000, refetchInterval: 60_000 });
}

export function useTipster(query: TipsterQuery) {
  return useQuery({ queryKey: ['tipster-bets', query], queryFn: ({ signal }) => fetchTipster(query, signal), placeholderData: keepPreviousData, staleTime: 30_000, refetchInterval: 60_000 });
}

export function useAgreement(query: Bet365Query) {
  return useQuery({ queryKey: ['agreement-bets', query], queryFn: ({ signal }) => fetchAgreement(query, signal), placeholderData: keepPreviousData, staleTime: 30_000, refetchInterval: 60_000 });
}

/** The models at bet365 with Pinnacle as the judge give the same kind of answer. */
const judged = { goals: fetchGoalBets, asian: fetchAsianCorners, lines: fetchCornerLines, fresh: fetchFreshGoals, parts: fetchFreshCorners, form: fetchTeamCorners, halves: fetchCornerHalves, shots: fetchTeamShots, targets: fetchTeamTargets, adaptive: fetchAdaptiveCorners };
export function useGoalBets(kind: keyof typeof judged, query: Bet365Query) {
  return useQuery({ queryKey: ['goal-bets', kind, query], queryFn: ({ signal }) => judged[kind](query, signal), placeholderData: keepPreviousData, staleTime: 30_000, refetchInterval: 60_000 });
}

/** Dagens spel. The whole list comes in one answer. */
export function useDaily(status: 'pending' | 'settled', stakes: StakeChoice | null = null) {
  return useQuery({ queryKey: ['daily-bets', status, stakes], queryFn: ({ signal }) => fetchDaily({ status, limit: 200, stakes }, signal), placeholderData: keepPreviousData, staleTime: 30_000, refetchInterval: 60_000 });
}

export function useStyle(query: Bet365Query) {
  return useQuery({ queryKey: ['style-bets', query], queryFn: ({ signal }) => fetchStyle(query, signal), placeholderData: keepPreviousData, staleTime: 30_000, refetchInterval: 60_000 });
}

export function useLineupBets(query: Bet365Query) {
  return useQuery({ queryKey: ['lineup-bets', query], queryFn: ({ signal }) => fetchLineupBets(query, signal), placeholderData: keepPreviousData, staleTime: 30_000, refetchInterval: 60_000 });
}

export function usePlusLines(query: PlusQuery) {
  return useQuery({ queryKey: ['plus-lines', query], queryFn: ({ signal }) => fetchPlusLines(query, signal), placeholderData: keepPreviousData, staleTime: 30_000, refetchInterval: 60_000 });
}

export function useModel() {
  return useQuery({ queryKey: ['model'], queryFn: ({ signal }) => fetchModel(signal), staleTime: 30_000 });
}

export function useFormulaPerformance(query: FormulaPerformanceQuery = {}) {
  return useQuery({
    queryKey: ['formula-performance', query],
    queryFn: ({ signal }) => fetchFormulaPerformance(query, signal),
    placeholderData: keepPreviousData,
    staleTime: 30_000,
  });
}

export function useSystemStatus() {
  return useQuery({ queryKey: ['system'], queryFn: ({ signal }) => fetchSystem(signal), staleTime: 15_000 });
}

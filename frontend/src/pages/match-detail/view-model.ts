import type {
  MatchDetailResponse,
  NullableNumberMap,
  TeamProfileSummary,
  TeamStatRow,
} from '../../domain/types';

export type MatchPeriod = 'ALL' | '1ST' | '2ND';
export type TeamSide = 'home' | 'away';

const STAT_ORDER = [
  'expectedGoals',
  'totalShots',
  'shotsOnGoal',
  'totalShotsInsideBox',
  'touchesInOppBox',
  'passes',
  'accuratePasses',
  'ballPossession',
  'bigChanceCreated',
  'goalkeeperSaves',
  'cornerKicks',
] as const;

export const STAT_LABELS: Record<string, string> = {
  expectedGoals: 'Förväntade mål (xG)',
  totalShots: 'Skott',
  totalShotsOnGoal: 'Skott',
  shotsOnGoal: 'Skott på mål',
  totalShotsInsideBox: 'Skott i straffområdet',
  touchesInOppBox: 'Bollkontakter i straffområdet',
  passes: 'Passningar',
  accuratePasses: 'Lyckade passningar',
  ballPossession: 'Bollinnehav %',
  bigChanceCreated: 'Stora chanser',
  goalkeeperSaves: 'Räddningar',
  cornerKicks: 'Hörnor',
};

export const TEN_MINUTE_INTERVALS = [
  '0-10',
  '11-20',
  '21-30',
  '31-40',
  '41-50',
  '51-60',
  '61-70',
  '71-80',
  '81-90',
] as const;

function numeric(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function ratio(value: number | null, max: number): number | null {
  return value === null || max <= 0 ? null : Math.min(Math.max(value / max, 0), 1);
}

function roundedDifference(home: number | null, away: number | null) {
  if (home === null || away === null) return { leader: 'missing' as const, value: null };
  if (home === away) return { leader: 'equal' as const, value: 0 };
  return {
    leader: home > away ? 'home' as const : 'away' as const,
    value: Math.round(Math.abs(home - away) * 100) / 100,
  };
}

function statTeam(
  row: TeamStatRow,
  side: TeamSide,
  scaleMax: number,
) {
  const prefix = side === 'home' ? 'home' : 'away';
  const forValue = numeric(row[`${prefix}ForValue`]);
  const againstValue = numeric(row[`${prefix}AgainstValue`]);
  const forLeagueAverage = numeric(row[`${prefix}ForLeagueAverage`]);
  const againstLeagueAverage = numeric(row[`${prefix}AgainstLeagueAverage`]);
  return {
    for: {
      value: forValue,
      rank: numeric(row[`${prefix}ForRank`]),
      leagueAverage: forLeagueAverage,
      ratio: ratio(forValue, scaleMax),
      leagueRatio: ratio(forLeagueAverage, scaleMax),
    },
    against: {
      value: againstValue,
      rank: numeric(row[`${prefix}AgainstRank`]),
      leagueAverage: againstLeagueAverage,
      ratio: ratio(againstValue, scaleMax),
      leagueRatio: ratio(againstLeagueAverage, scaleMax),
    },
  };
}

export function buildStatComparison(data: MatchDetailResponse, period: MatchPeriod) {
  const order = new Map<string, number>(STAT_ORDER.map((key, index) => [key, index]));
  return [...data.teamStats]
    .filter((row) => row.period === period && order.has(row.statKey))
    .sort((left, right) => (order.get(left.statKey) ?? 99) - (order.get(right.statKey) ?? 99))
    .map((saved) => {
      // All matches of a team forecast better than the ones at the venue alone (scripts/offline_v2/test_comparison_matches.py).
      const row = { ...saved, ...saved.allMatches };
      const scaleValues = [
        row.homeForValue,
        row.homeAgainstValue,
        row.awayForValue,
        row.awayAgainstValue,
        row.homeForLeagueAverage,
        row.homeAgainstLeagueAverage,
        row.awayForLeagueAverage,
        row.awayAgainstLeagueAverage,
      ].map(numeric).filter((value): value is number => value !== null);
      const scaleMax = Math.max(...scaleValues, 0);
      return {
        key: row.statKey,
        label: STAT_LABELS[row.statKey] ?? row.statKey,
        scaleMax,
        home: statTeam(row, 'home', scaleMax),
        away: statTeam(row, 'away', scaleMax),
        forDelta: roundedDifference(numeric(row.homeForValue), numeric(row.awayForValue)),
        againstDelta: roundedDifference(numeric(row.homeAgainstValue), numeric(row.awayAgainstValue)),
        allMatches: Boolean(saved.allMatches),
      };
    });
}

function profileMap(
  profile: TeamProfileSummary | null,
  group: 'shotsPerMinute' | 'shotsPerTenMinutes',
  side: 'for' | 'against',
): NullableNumberMap {
  return profile?.specials[group]?.[side] ?? {};
}

function leagueMap(
  profile: TeamProfileSummary | null,
  group: 'shotsPerMinute' | 'shotsPerTenMinutes',
  side: 'for' | 'against',
): NullableNumberMap {
  return profile?.specials.leagueAverage?.[group]?.[side] ?? {};
}

function deltaPercent(value: number | null, leagueAverage: number | null): number | null {
  if (value === null || leagueAverage === null || leagueAverage === 0) return null;
  return ((value - leagueAverage) / leagueAverage) * 100;
}

/** Shots per half hour read better than 0.13 per minute. */
const TEMPO_MINUTES = 30;

/**
 * Both teams' shots in each state of this match: the league's pace there times the team's own shot level times what the opponent
 * allows. On later matches each part made it better (scripts/offline_v2/test_state_habits.py), while a team's own number in a
 * state, which rests on few minutes, was further off.
 */
export function buildShotTempoView(data: MatchDetailResponse) {
  const { home, away } = data.teamProfiles;
  const side = (profile: TeamProfileSummary | null, opponent: TeamProfileSummary | null, state: 'leading' | 'tied' | 'trailing') => {
    const per = (value: number | null) => (value === null ? null : value * TEMPO_MINUTES);
    const soFar = per(numeric(profileMap(profile, 'shotsPerMinute', 'for')[state]));
    const league = per(numeric(leagueMap(profile, 'shotsPerMinute', 'for')[state]));
    const own = profile?.specials.habits?.traits.shots;
    const allowed = opponent?.specials.habits?.traits.shotsAgainst;
    const forecast = own && allowed && league !== null ? league * (own.expected / own.leagueAverage) * (allowed.expected / allowed.leagueAverage) : null;
    return { value: forecast ?? soFar, soFar: forecast === null ? null : soFar, league, forecast: forecast !== null };
  };
  const rows = [
    { key: 'home', home: side(home, away, 'leading'), away: side(away, home, 'trailing') },
    { key: 'tied', home: side(home, away, 'tied'), away: side(away, home, 'tied') },
    { key: 'away', home: side(home, away, 'trailing'), away: side(away, home, 'leading') },
  ] as const;
  return stateRows(rows);
}

interface StateSide { value: number | null; soFar: number | null; league: number | null; forecast: boolean; }

/** One scale for all three states, so that the bars can be compared across them. */
function stateRows(rows: readonly { key: 'home' | 'tied' | 'away'; home: StateSide; away: StateSide }[]) {
  const scaleMax = Math.max(0, ...rows.flatMap((row) => [row.home.value, row.away.value, row.home.league, row.away.league]).map((value) => value ?? 0));
  const tied = rows.find((row) => row.key === 'tied')!;
  // A forecast is compared with the same team's number when level, which tells how much more or less it does.
  const bar = (view: StateSide, level: StateSide) => ({
    ...view, ratio: ratio(view.value, scaleMax), leagueRatio: ratio(view.league, scaleMax),
    deltaPercent: !view.forecast ? deltaPercent(view.value, view.league) : view === level ? null : deltaPercent(view.value, level.value),
  });
  return rows.map((row) => ({ key: row.key, scaleMax, home: bar(row.home, tied.home), away: bar(row.away, tied.away) }));
}

/** Corners after the break by half-time score, one goal up, level or one down (scripts/offline_v2/test_half_time.py, all matches). */
const CORNERS_AFTER_BREAK = { leading: 0.82, tied: 1.01, trailing: 1.26 };

/** Corners each team can be expected to take in the second half, by who leads at half-time. Null without habits for both teams. */
export function buildHalfTimeCorners(data: MatchDetailResponse) {
  const row = data.teamStats.find((item) => item.statKey === 'cornerKicks' && item.period === '2ND');
  const strength = (own: TeamProfileSummary | null, opponent: TeamProfileSummary | null) => {
    const corners = own?.specials.habits?.traits.corners;
    const allowed = opponent?.specials.habits?.traits.cornersAgainst;
    return corners && allowed ? (corners.expected / corners.leagueAverage) * (allowed.expected / allowed.leagueAverage) : null;
  };
  const { home, away } = data.teamProfiles;
  const teams = [[numeric(row?.homeForLeagueAverage), strength(home, away)], [numeric(row?.awayForLeagueAverage), strength(away, home)]] as const;
  if (teams.some((team) => team.includes(null))) return null;
  const side = (team: 0 | 1, state: keyof typeof CORNERS_AFTER_BREAK): StateSide => {
    const league = teams[team][0]! * CORNERS_AFTER_BREAK[state];
    return { value: league * teams[team][1]!, soFar: null, league, forecast: true };
  };
  return stateRows([
    { key: 'home', home: side(0, 'leading'), away: side(1, 'trailing') },
    { key: 'tied', home: side(0, 'tied'), away: side(1, 'tied') },
    { key: 'away', home: side(0, 'trailing'), away: side(1, 'leading') },
  ]);
}

function intervalValues(map: NullableNumberMap): Array<number | null> {
  return TEN_MINUTE_INTERVALS.map((interval) => numeric(map[interval]));
}

export function buildTenMinuteView(data: MatchDetailResponse) {
  const team = (profile: TeamProfileSummary | null) => ({
    forValues: intervalValues(profileMap(profile, 'shotsPerTenMinutes', 'for')),
    againstValues: intervalValues(profileMap(profile, 'shotsPerTenMinutes', 'against')),
    leagueForValues: intervalValues(leagueMap(profile, 'shotsPerTenMinutes', 'for')),
    leagueAgainstValues: intervalValues(leagueMap(profile, 'shotsPerTenMinutes', 'against')),
  });
  const home = team(data.teamProfiles.home);
  const away = team(data.teamProfiles.away);
  const values = [
    ...home.forValues,
    ...home.againstValues,
    ...home.leagueForValues,
    ...home.leagueAgainstValues,
    ...away.forValues,
    ...away.againstValues,
    ...away.leagueForValues,
    ...away.leagueAgainstValues,
  ].filter((value): value is number => value !== null);
  return {
    intervals: [...TEN_MINUTE_INTERVALS],
    home,
    away,
    scaleMax: Math.max(...values, 0),
  };
}

function firstGoal(profile: TeamProfileSummary | null, key: string): number | null {
  return numeric(profile?.specials.firstGoal?.[key]);
}

export function buildFirstGoalView(data: MatchDetailResponse) {
  const home = data.teamProfiles.home;
  const away = data.teamProfiles.away;
  const marker = (
    key: string,
    side: TeamSide,
    event: 'scored' | 'conceded',
    minute: number | null,
  ) => ({
    key,
    side,
    event,
    minute,
    position: minute === null ? null : Math.min(Math.max(minute / 90, 0), 1),
  });
  return {
    home: {
      scoreFirstPercentage: firstGoal(home, 'scoreFirstPercentage'),
      concedeFirstPercentage: firstGoal(home, 'concedeFirstPercentage'),
      scoreFirstRank: firstGoal(home, 'rank-scoreFirstPercentage'),
      concedeFirstRank: firstGoal(home, 'rank-concedeFirstPercentage'),
    },
    away: {
      scoreFirstPercentage: firstGoal(away, 'scoreFirstPercentage'),
      concedeFirstPercentage: firstGoal(away, 'concedeFirstPercentage'),
      scoreFirstRank: firstGoal(away, 'rank-scoreFirstPercentage'),
      concedeFirstRank: firstGoal(away, 'rank-concedeFirstPercentage'),
    },
    markers: [
      marker('home-scored', 'home', 'scored', firstGoal(home, 'averageTimeScoredFirst')),
      marker('home-conceded', 'home', 'conceded', firstGoal(home, 'averageTimeConcededFirst')),
      marker('away-scored', 'away', 'scored', firstGoal(away, 'averageTimeScoredFirst')),
      marker('away-conceded', 'away', 'conceded', firstGoal(away, 'averageTimeConcededFirst')),
    ],
  };
}

export type StatComparisonRow = ReturnType<typeof buildStatComparison>[number];
export type ShotTempoState = ReturnType<typeof buildShotTempoView>[number];
export type TenMinuteView = ReturnType<typeof buildTenMinuteView>;
export type FirstGoalView = ReturnType<typeof buildFirstGoalView>;

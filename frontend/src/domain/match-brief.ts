import { CLEAR_FAVOURITE } from './favourites';
import { COUNT_NAMES, expectedCounts, findings, type Finding, type Shooter, type TeamHabits } from './habits';
import { goalsBefore } from './live-goals';

/** Below this the match belongs to the most even third (scripts/offline_v2/measure_match_kinds.py). */
const EVEN = 0.29;
/** Both teams together must differ this much from the league to be worth a line. */
const UNUSUAL = 0.1;
/** Ninth lowest in the league can be sure without being worth a line. */
const LAST_PLACE = 5;
/** Fewer matches than this say little about who shoots the most. */
const LEAST_MATCHES = 5;

export type Strength = 'home' | 'away' | 'slight-home' | 'slight-away' | 'even';
export interface MatchBriefView {
  goals: { home: number; away: number; strength: Strength } | null;
  teams: Record<'home' | 'away', { findings: Finding[]; shooter: Shooter | null }>;
  count: { name: string; value: number; league: number } | null;
}

function strengthOf(gap: number): Strength {
  if (Math.abs(gap) <= EVEN) return 'even';
  const side = gap > 0 ? 'home' : 'away';
  return Math.abs(gap) >= CLEAR_FAVOURITE ? side : `slight-${side}`;
}

/** Who the odds have as favourite. They decide the headline when we have them, so that it never says something else than the chances below it. */
export function strengthFromOdds({ home, away }: { home: number; away: number }): Strength {
  const gap = home - away;
  if (Math.abs(gap) < 0.1) return 'even';
  const side = gap > 0 ? 'home' : 'away';
  return Math.max(home, away) >= 0.6 ? side : `slight-${side}`;
}

/** The player with most shots a match. */
const topShooter = (habits: TeamHabits | undefined) => [...(habits?.shooters ?? [])].filter((player) => player.matches >= LEAST_MATCHES)
  .sort((a, b) => b.shots / b.matches - a.shots / a.matches)[0] ?? null;

/** What to know before the match. Only numbers the page already shows further down. Null when there is nothing to say. */
export function matchBrief(home: TeamHabits | undefined, away: TeamHabits | undefined): MatchBriefView | null {
  const [h, a] = home?.goals && away?.goals ? goalsBefore(home.goals, away.goals) : [null, null];
  const [count] = expectedCounts(home, away)
    .map((row) => ({ name: COUNT_NAMES[row.stat], value: row.home + row.away, league: row.league.home + row.league.away }))
    .filter((row) => Math.abs(row.value / row.league - 1) >= UNUSUAL)
    .sort((x, y) => Math.abs(y.value / y.league - 1) - Math.abs(x.value / x.league - 1));
  const team = (habits: TeamHabits | undefined) => ({ findings: findings('', habits).filter((row) => row.place <= LAST_PLACE).slice(0, 2), shooter: topShooter(habits) });
  const view = { goals: h !== null && a !== null ? { home: h, away: a, strength: strengthOf(h - a) } : null, teams: { home: team(home), away: team(away) }, count: count ?? null };
  const said = [view.teams.home, view.teams.away].some((row) => row.findings.length || row.shooter);
  return view.goals || said || view.count ? view : null;
}

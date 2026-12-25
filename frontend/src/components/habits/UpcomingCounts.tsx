import { Link } from 'react-router-dom';
import { count, when } from '../../domain/count-bets';
import { COUNT_NAMES, expectedCounts, type CountStat, type HabitTeam } from '../../domain/habits';
import { matchDetailPath } from '../../domain/match-route';
import type { ScheduledMatch } from '../../domain/types';

export interface UpcomingCount { match: ScheduledMatch; side: 'home' | 'away'; value: number; league: number; }

/** One row per team and coming match, furthest above the league's normal first. */
export function upcomingCounts(matches: ScheduledMatch[], teams: HabitTeam[], stat: CountStat, now: number): UpcomingCount[] {
  const habits = new Map(teams.map((team) => [team.teamKey, team.habits]));
  return matches.flatMap((match) => {
    if (!match.startTime || match.state === 'finished' || Date.parse(match.startTime) < now) return [];
    const row = expectedCounts(habits.get(match.homeTeamKey ?? ''), habits.get(match.awayTeamKey ?? '')).find((item) => item.stat === stat);
    return row ? (['home', 'away'] as const).map((side) => ({ match, side, value: row[side], league: row.league[side] })) : [];
  }).sort((a, b) => b.value / b.league - a.value / a.league);
}

export function UpcomingCounts({ rows, stat }: { rows: UpcomingCount[]; stat: CountStat }) {
  return (
    <div className="bet-table upcoming-counts">
      <table>
        <thead><tr><th scope="col">Lag och match</th><th scope="col">{COUNT_NAMES[stat]}, väntat</th><th scope="col">Ligan</th></tr></thead>
        <tbody>
          {rows.map(({ match, side, value, league }) => (
            <tr key={`${match.matchKey}:${side}`}>
              <th scope="row"><Link to={matchDetailPath(match.matchKey)}>{side === 'home' ? match.homeTeamName : match.awayTeamName}<small>{when(match.startTime!)}, {side === 'home' ? `hemma mot ${match.awayTeamName}` : `borta mot ${match.homeTeamName}`}</small></Link></th>
              <td><strong>{count(value)}</strong></td>
              <td>{count(league)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

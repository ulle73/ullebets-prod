import { Link } from 'react-router-dom';
import type { GoalCounts, TeamGoals } from '../domain/recent';

type Row = Exclude<keyof GoalCounts, 'matches'>;
const ROWS: [Row, string][] = [['over15', 'Över 1,5 mål'], ['over25', 'Över 2,5 mål'], ['over35', 'Över 3,5 mål'], ['both', 'Båda lagen gör mål'], ['clean', 'Håller nollan'], ['blank', 'Gör inget mål']];

const percent = (counts: GoalCounts, row: Row) => (counts.matches ? `${Math.round((100 * counts[row]) / counts.matches)} %` : '–');

function Cell({ counts, row }: { counts: GoalCounts; row: Row }) {
  return <td>{percent(counts, row)}{counts.matches > 0 && <small>{counts[row]} av {counts.matches}</small>}</td>;
}

/** How often the season's matches had many goals, goals at both ends or a clean sheet. What has happened, never a chance. */
export function GoalShares({ teams, league }: { teams: { name: string; tone: 'home' | 'away'; goals: TeamGoals }[]; league: GoalCounts }) {
  return (
    <>
      <div className="form-tables goal-shares">
        {teams.map(({ name, tone, goals }) => (
          <div className="bet-table" key={tone}>
            <table>
              <thead><tr><th scope="col">{teams.length > 1 ? <span className={`team-dot team-dot--${tone}`}>{name}</span> : 'Andel av matcherna'}</th><th scope="col">Alla</th><th scope="col">Hemma</th><th scope="col">Borta</th><th scope="col">Ligan</th></tr></thead>
              <tbody>
                {ROWS.map(([row, label]) => (
                  <tr key={row}><th scope="row">{label}</th><Cell counts={goals.all} row={row} /><Cell counts={goals.home} row={row} /><Cell counts={goals.away} row={row} /><td>{percent(league, row)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      </div>
      <p className="habit-note">Den här säsongen. Det är vad som har hänt, inte vad som händer härnäst: på 969 senare matcher gissade lagens egna andelar inte säkert bättre än ligans. Lita inte på skillnaden mellan hemma och borta: <Link to="/statistik?visa=myter&amne=form">den höll inte i vårt test</Link>.</p>
    </>
  );
}

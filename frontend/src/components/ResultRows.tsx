import { Link } from 'react-router-dom';
import { TeamCrest } from './TeamCrest';
import { one, outcome, type RecentMatch } from '../domain/recent';

const WORD = { V: 'Vinst', O: 'Oavgjort', F: 'Förlust' };
const day = (iso: string, year: boolean) => new Date(iso).toLocaleDateString('sv-SE', { day: 'numeric', month: 'short', ...(year ? { year: 'numeric' } : {}), timeZone: 'Europe/Stockholm' });

/** Results seen from one team, with what the chances were worth. */
export function ResultRows({ matches, year = false }: { matches: RecentMatch[]; year?: boolean }) {
  return (
    <table>
      <thead><tr><th scope="col">Motståndare</th><th scope="col">Resultat</th><th scope="col">Chanser</th></tr></thead>
      <tbody>
        {matches.map((match) => {
          const result = outcome(match);
          return (
            <tr key={match.matchKey}>
              <th scope="row"><Link to={`/matcher/${encodeURIComponent(match.matchKey)}`}><TeamCrest name={match.opponentName} teamKey={match.opponentKey} size="xs" /><span>{match.opponentName}<small>{day(match.startTime, year)}, {match.atHome ? 'hemma' : 'borta'}</small></span></Link></th>
              <td><b className={`recent__chip is-${result}`} title={WORD[result]}>{result}</b>{match.scored}–{match.conceded}</td>
              <td className="recent__chances">{match.expectedScored === null || match.expectedConceded === null ? '—' : `${one(match.expectedScored)}–${one(match.expectedConceded)}`}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

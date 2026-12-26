import { Link } from 'react-router-dom';
import { TeamCrest } from '../../components/TeamCrest';
import { outcome, summary, type MatchContext, type RecentMatch } from '../../domain/recent';

const WORD = { V: 'Vinst', O: 'Oavgjort', F: 'Förlust' };
const one = (value: number) => value.toLocaleString('sv-SE', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const day = (iso: string, year: boolean) => new Date(iso).toLocaleDateString('sv-SE', { day: 'numeric', month: 'short', ...(year ? { year: 'numeric' } : {}), timeZone: 'Europe/Stockholm' });

function Rows({ matches, year = false }: { matches: RecentMatch[]; year?: boolean }) {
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

function Team({ name, matches }: { name: string; matches: RecentMatch[] }) {
  const { points, scored, conceded, chances } = summary(matches);
  return (
    <div className="recent__team">
      <h3>{name}</h3>
      <p>{points} poäng på {matches.length} {matches.length === 1 ? 'match' : 'matcher'}. Mål {scored}–{conceded}{chances && <>, chanser <strong>{one(chances.scored)}–{one(chances.conceded)}</strong></>}.</p>
      <Rows matches={matches} />
    </div>
  );
}

/** The last results of both teams, with what the chances were worth beside the score. */
export function RecentMatches({ context, homeName, awayName }: { context: MatchContext; homeName: string; awayName: string }) {
  return (
    <section id="form" className="analytics-panel recent" aria-label="Senaste matcherna">
      <header className="analytics-section-title"><h2>Senaste matcherna</h2></header>
      <div className="recent__teams">
        {context.home.length > 0 && <Team name={homeName} matches={context.home} />}
        {context.away.length > 0 && <Team name={awayName} matches={context.away} />}
        {context.meetings.length > 0 && <div className="recent__team recent__team--meetings"><h3>Inbördes möten</h3><p>Sett från {homeName}. Så få matcher säger lite om nästa.</p><Rows matches={context.meetings} year /></div>}
      </div>
      <p className="habit-note">Lagets egna mål står först. <strong>Chanser</strong> är hur många mål lagens avslut brukar ge. Fler mål än så brukar inte hålla i sig.</p>
    </section>
  );
}

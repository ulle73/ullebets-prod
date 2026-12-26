import { count } from '../../domain/count-bets';
import { COUNT_NAMES, type ExpectedCount } from '../../domain/habits';

/** Fouls, cards, tackles and the like to expect from each team, beside the league's normal at the same venue. */
export function ExpectedCounts({ rows, homeName, awayName }: { rows: ExpectedCount[]; homeName: string; awayName: string }) {
  if (!rows.length) return null;
  return (
    <section id="vantat" className="analytics-panel" aria-label="Väntat i matchen">
      <header className="analytics-section-title"><h2>Väntat i matchen</h2><span>Antal per lag</span></header>
      <div className="bet-table expected-counts">
        <table>
          <thead><tr><th scope="col"><span className="sr-only">Statistik</span></th><th scope="col"><span className="team-dot team-dot--home">{homeName}</span></th><th scope="col"><span className="team-dot team-dot--away">{awayName}</span></th></tr></thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.stat}>
                <th scope="row">{COUNT_NAMES[row.stat]}</th>
                {(['home', 'away'] as const).map((side) => <td key={side}><strong>{count(row[side])}</strong><small>Ligan {count(row.league[side])}</small></td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="habit-note">Räknat på vad laget brukar göra och vad motståndaren brukar locka fram. Domaren är inte med. Vi visar ingen chans för över eller under: den höll inte i vårt test av fouls, gula kort och offside, och är inte testad för de andra.</p>
    </section>
  );
}

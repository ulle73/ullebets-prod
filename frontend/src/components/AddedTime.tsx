import { count } from '../domain/count-bets';
import { ADDED_TIME } from '../domain/added-time';

const most = Math.max(...ADDED_TIME.map((row) => row.now));

/** How long the referees let the matches go on, longest first. */
export function AddedTime() {
  return (
    <section className="added-time" aria-labelledby="added-time">
      <h2 id="added-time">Tilläggstid</h2>
      <div className="bet-table unibet-fees">
        <table>
          <thead><tr><th scope="col">Liga</th><th scope="col">Efter 90 minuter</th><th scope="col">Förut</th><th scope="col">Före paus</th></tr></thead>
          <tbody>
            {ADDED_TIME.map((row) => (
              <tr key={row.league}>
                <th scope="row">{row.league}</th>
                <td><div><i aria-hidden="true"><b style={{ width: `${(100 * row.now) / most}%` }} /></i><strong>{count(row.now)} min</strong></div></td>
                <td>{count(row.before)}</td>
                <td>{count(row.first)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="habit-note">Minuter som domaren visar på tavlan, i snitt sedan 15 september. Förut är tillägget efter 90 minuter i matcherna dessförinnan, från hösten 2025. I 18 % av matcherna kommer minst ett mål efter minut 90.</p>
      <p className="habit-note">Jämna matcher får 0,7 minuter mer än de som är avgjorda med två mål eller fler. 1&nbsp;407 matcher, Championship och Eredivisie är inte med.</p>
    </section>
  );
}

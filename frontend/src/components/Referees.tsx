import { useReferees } from '../data/queries';
import { Skeleton } from './Skeleton';
import { StateNotice } from './StateNotice';
import { count } from '../domain/count-bets';
import { every } from '../domain/lineup';

const COUNTRIES: Record<string, string> = { England: 'England', Spain: 'Spanien', Italy: 'Italien', Germany: 'Tyskland', France: 'Frankrike', Netherlands: 'Nederländerna', Brazil: 'Brasilien', Australia: 'Australien' };

/** How often the referees of our matches show cards, most first. */
export function Referees() {
  const query = useReferees();
  const rows = query.data?.referees ?? [];
  if (query.isLoading) return <Skeleton title="Hämtar domarna" rows={10} />;
  if (query.isError) return <StateNotice state="failed" title="Domarna kunde inte hämtas" detail="Försök igen om en stund." />;
  if (rows.length < 2) return <StateNotice state="empty" title="Inga domare än" detail="De läggs till när de utses till matcher vi följer." />;
  const most = Math.max(...rows.map((row) => row.yellowPerGame));
  return (
    <section className="added-time referees" aria-labelledby="referees">
      <h2 id="referees">Domarna som visar flest kort</h2>
      <div className="bet-table unibet-fees">
        <table>
          <thead><tr><th scope="col">Domare</th><th scope="col">Gula per match</th><th scope="col">Utvisning</th><th scope="col">Matcher</th></tr></thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.name}>
                <th scope="row">{row.name}{row.country && <span>{COUNTRIES[row.country] ?? row.country}</span>}</th>
                <td><div><i aria-hidden="true"><b style={{ width: `${(100 * row.yellowPerGame) / most}%` }} /></i><strong>{count(row.yellowPerGame)}</strong></div></td>
                <td>{every(row.redPerGame) ?? '—'}</td>
                <td>{row.games.toLocaleString('sv-SE')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="habit-note">{rows.length} domare som har dömt matcher vi följer. Fler kommer till efter hand. Siffrorna gäller hela karriären och alla tävlingar, så jämför helst domare från samma land.</p>
      <p className="habit-note">Se listan som bakgrund, inte som speltips. Vi har testat på 677 matcher om domarens tidigare matcher hos oss hjälper till att förutsäga korten i nästa. Det gjorde de inte säkert.</p>
    </section>
  );
}

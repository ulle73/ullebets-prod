import { CARD_REASONS } from '../domain/card-reasons';
import { percent } from '../domain/count-bets';
import { share } from '../domain/habits';

const STATES = [['behind', 'Underläge'], ['level', 'Lika'], ['ahead', 'Ledning']] as const;

function Change({ value }: { value: number | null }) {
  if (value === null) return <span className="card-reasons__same">Som vanligt</span>;
  return <strong className={value > 0 ? 'is-more' : 'is-fewer'}>{value < -0.9 ? 'Nästan inga' : `${percent(value).replace(/,0/, '')}`}</strong>;
}

/** Why the cards are shown, and how that changes with the score. */
export function CardReasons() {
  return (
    <section className="added-time card-reasons" aria-labelledby="card-reasons">
      <h2 id="card-reasons">Varför spelarna får gula kort</h2>
      <p className="habit-note leads-answer"><strong>Ställningen ändrar varför, inte hur många.</strong> Laget som ligger under protesterar mer, laget som leder maskar mer. Totalt får de ungefär lika många kort som vanligt.</p>
      <div className="bet-table bet-table--stack after-spell">
        <table>
          <thead><tr><th scope="col">Orsak</th><th scope="col">Av korten</th>{STATES.map(([key, name]) => <th scope="col" key={key}>{name}</th>)}</tr></thead>
          <tbody>
            {CARD_REASONS.map((row) => (
              <tr key={row.name}>
                <th scope="row">{row.name}<span>{row.text}</span></th>
                <td data-label="Av korten">{share(row.share)}</td>
                {STATES.map(([key, name]) => <td data-label={name} key={key}><Change value={row[key]} /></td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="habit-note">Jämfört med vad samma lag brukar få i samma minuter. ”Som vanligt” betyder att vi inte hittade någon säker skillnad. Räknat den 26 december 2026 på 1&nbsp;212 matcher utan rött kort. Kort till tränare är inte med, och för 2 av 100 kort saknas orsaken. Vi har inte testat det mot oddsen.</p>
    </section>
  );
}

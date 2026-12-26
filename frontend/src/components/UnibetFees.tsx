import { count } from '../domain/count-bets';
import { UNIBET_FEES } from '../domain/unibet-fees';
import { OddsSize } from './OddsSize';

const most = Math.max(...UNIBET_FEES.map((fee) => fee.keeps));

/** What Unibet keeps on each kind of bet, cheapest first. */
export function UnibetFees() {
  return (
    <>
      <div className="bet-table unibet-fees">
        <table>
          <thead><tr><th scope="col">Spelform</th><th scope="col">Unibet behåller av 100 kr</th></tr></thead>
          <tbody>
            {UNIBET_FEES.map((fee) => (
              <tr key={fee.name}>
                <th scope="row">{fee.name}{fee.note && <span>{fee.note}</span>}</th>
                <td><div><i aria-hidden="true"><b style={{ width: `${(100 * fee.keeps) / most}%` }} /></i><strong>{count(fee.keeps)} kr</strong></div></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="habit-note">Ju mindre Unibet behåller, desto lättare är det att gå plus. På flest skott på mål måste du ha rätt klart oftare än på 1X2 för att gå jämnt ut.</p>
      <p className="habit-note">Räknat på de sista sparade oddsen före avspark i 174 matcher i sju ligor, 26 december 2026. Championship och Eredivisie är inte med. På skott och skott på mål har Unibet bara odds på över, så där går avgiften inte att räkna ut.</p>
      <OddsSize />
    </>
  );
}

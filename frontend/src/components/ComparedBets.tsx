import { percent, units, type CountSummary } from '../domain/count-bets';

/** Results side by side, one row for each way to bet. */
export function ComparedBets({ label, first, rows }: { label: string; /** What a row is, the head of the first column. */ first: string; rows: [string, CountSummary][] }) {
  return (
    <div className="bet-table bet-table--stack">
      <table aria-label={label}>
        <thead><tr><th scope="col">{first}</th><th scope="col">Spel</th><th scope="col">Rättade</th><th scope="col">Vunna</th><th scope="col">Resultat</th></tr></thead>
        <tbody>
          {rows.map(([name, row]) => (
            <tr key={name}>
              <th scope="row">{name}</th><td data-label="Spel">{row.bets}</td><td data-label="Rättade">{row.settled}</td><td data-label="Vunna">{row.settled ? row.won : '—'}</td>
              <td data-label="Resultat" className={row.roi === null ? undefined : row.roi >= 0 ? 'is-won' : 'is-lost'}>{row.roi === null ? '—' : `${units(row.profit)} (${percent(row.roi)})`}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

import { wentOver, type Earlier } from '../../domain/prices';

const date = (row: Earlier) => new Date(row.at * 1000).toLocaleDateString('sv-SE', { timeZone: 'Europe/Stockholm', day: 'numeric', month: 'short', year: 'numeric' });

/** One column per earlier match, oldest to the left, with the line drawn across. */
function Columns({ rows, line }: { rows: Earlier[]; line: number }) {
  const shown = [...rows].reverse();
  const top = Math.max(line + 1, ...rows.map((row) => row.value));
  const step = 284 / shown.length;
  const y = (value: number) => 74 - (value / top) * 70;
  return (
    <svg viewBox="0 0 284 76" className="hits-graph" aria-hidden="true">
      {shown.map((row, i) => <rect key={row.id} x={i * step + step * .12} width={Math.min(step * .76, 18)} y={y(row.value)} height={Math.max(1.5, 74 - y(row.value))} rx={Math.min(2, step * .2)} className={row.value > line ? 'is-over' : undefined} />)}
      <line x1="0" x2="284" y1={y(line)} y2={y(line)} />
    </svg>
  );
}

export function HitHistory({ rows, line, names, note }: { rows: Earlier[]; line: number; names: Record<'home' | 'away', string>; note?: string }) {
  const over = wentOver(rows, line);
  const parts = (['home', 'away'] as const).flatMap((team) => (['home', 'away'] as const).map((venue) => ({ team, venue, rows: rows.filter((row) => row.team === team && row.venue === venue) }))).filter((part) => part.rows.length);
  const limit = line.toLocaleString('sv-SE');
  return (
    <div className="hits">
      <p className="moves__head"><strong>{over} av {rows.length}</strong><span>gick över {limit} ({Math.round(over / rows.length * 100)} %)</span></p>
      <Columns rows={rows} line={line} />
      <ul className="hits__parts">{parts.map((part) => <li key={`${part.team}${part.venue}`}><span>{names[part.team]} {part.venue === 'home' ? 'hemma' : 'borta'}</span><strong>{wentOver(part.rows, line)}/{part.rows.length}</strong></li>)}</ul>
      {note && <p className="peek__note">{note}</p>}
      <div className="hits__list" tabIndex={0} role="group" aria-label="Alla matcher">
        <table>
          <tbody>{rows.map((row) => (
            <tr key={row.id}>
              <th scope="row">{date(row)}<span>{row.venue === 'home' ? `${names[row.team]} – ${row.opponent ?? 'okänt lag'}` : `${row.opponent ?? 'Okänt lag'} – ${names[row.team]}`}</span></th>
              <td className={row.value > line ? 'is-over' : undefined}>{row.value.toLocaleString('sv-SE')}<span className="sr-only">{row.value > line ? ' över' : ' under'}</span></td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  );
}

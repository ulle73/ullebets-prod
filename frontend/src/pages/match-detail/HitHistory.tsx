import { hitsOf, type Earlier, type EarlierGroup, type PriceSide } from '../../domain/prices';

const date = (row: Earlier) => new Date(row.at * 1000).toLocaleDateString('sv-SE', { timeZone: 'Europe/Stockholm', day: 'numeric', month: 'short', year: 'numeric' });

/** One column per earlier match, oldest to the left, with the line drawn across. */
function Columns({ rows, line, side }: { rows: Earlier[]; line: number; side: PriceSide }) {
  const shown = [...rows].sort((a, b) => a.at - b.at);
  const top = Math.max(line + 1, ...rows.map((row) => row.value));
  const step = 284 / shown.length;
  const y = (value: number) => 54 - (value / top) * 50;
  return (
    <svg viewBox="0 0 284 56" className="hits-graph" aria-hidden="true">
      {shown.map((row, i) => <rect key={row.id} x={i * step + step * .12} width={Math.min(step * .76, 18)} y={y(row.value)} height={Math.max(1.5, 54 - y(row.value))} rx={Math.min(2, step * .2)} className={hitsOf([row], line, side) ? 'is-hit' : undefined} />)}
      <line x1="0" x2="284" y1={y(line)} y2={y(line)} />
    </svg>
  );
}

/** How often a side of a line would have won in earlier matches like this one, and every match behind the number. */
export function HitHistory({ groups, line, side, names }: { groups: EarlierGroup[]; line: number; side: PriceSide; names: Record<'home' | 'away', string> }) {
  const rows = groups.flatMap((group) => group.rows);
  if (!rows.length) return <p className="peek__note">Vi har inga tidigare matcher att räkna på.</p>;
  const hits = hitsOf(rows, line, side);
  const label = ({ team, whose }: EarlierGroup) => `${names[team]} ${whose === 'against' ? 'släpper till ' : ''}${team === 'home' ? 'hemma' : 'borta'}${whose === 'both' ? ', båda lagen' : ''}`;
  return (
    <div className="hits">
      <p className="moves__head"><strong>{hits} av {rows.length}</strong><span>gick {side === 'over' ? 'över' : 'under'} {line.toLocaleString('sv-SE')} ({Math.round(hits / rows.length * 100)} %)</span></p>
      <Columns rows={rows} line={line} side={side} />
      <ul className="hits__parts">{groups.map((group) => <li key={group.team}><span>{label(group)}</span><strong>{hitsOf(group.rows, line, side)}/{group.rows.length}</strong></li>)}</ul>
      <div className="hits__list" tabIndex={0} role="group" aria-label="Alla matcher">
        {groups.map((group) => (
          <table key={group.team}>
            <caption>{label(group)}</caption>
            <tbody>{group.rows.map((row) => {
              const hit = hitsOf([row], line, side) > 0;
              const [team, other] = [names[row.team], row.opponent ?? 'okänt lag'];
              return (
                <tr key={row.id}>
                  <th scope="row">{date(row)}<span>{row.team === 'home' ? `${team} – ${other}` : `${other} – ${team}`}</span></th>
                  <td className={hit ? 'is-hit' : 'is-miss'}>{row.value.toLocaleString('sv-SE')}<span className="sr-only">{hit ? ' träff' : ' miss'}</span></td>
                </tr>
              );
            })}</tbody>
          </table>
        ))}
      </div>
    </div>
  );
}

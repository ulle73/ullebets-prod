import { Link } from 'react-router-dom';
import type { Booked } from '../../domain/habits';
import { POSITIONS } from './ShooterTable';

export interface BookedRow { player: Booked; teamName?: string | null; teamKey?: string; note?: string; to?: string; /** Will not play. */ out?: boolean; }

const hits = (values: number[]) => values.filter(Boolean).length;

export function sortBooked<T extends { player: Booked; out?: boolean }>(rows: T[]): T[] {
  return [...rows].sort((a, b) => Number(a.out ?? false) - Number(b.out ?? false) || b.player.order - a.player.order);
}

export function BookedTable({ rows, title, tone, most }: { rows: BookedRow[]; title?: string; tone?: 'home' | 'away'; most?: number }) {
  return (
    <div className="bet-table bet-table--stack shooter-table booked-table">
      {title && <h3 className={tone && `team-dot team-dot--${tone}`}>{title}</h3>}
      {rows.length ? <table>
        <thead><tr><th scope="col">Spelare</th><th scope="col">Senaste 10</th><th scope="col">Matcher med kort</th><th scope="col">Senaste 5</th></tr></thead>
        <tbody>
          {sortBooked(rows).slice(0, most).map(({ player, teamName, teamKey, note, to, out }) => {
            const last = player.last.slice(-10);
            return (
              <tr key={`${teamKey ?? ''}:${player.playerId}`} className={out ? 'is-out' : undefined}>
                <th scope="row">{player.name}<span>{teamKey ? <Link to={`/lag/${encodeURIComponent(teamKey)}`}>{teamName}</Link> : POSITIONS[player.position ?? ''] ?? ''}{note && (to ? <> · <Link to={to}>{note}</Link></> : ` · ${note}`)}</span></th>
                <td className="shooter-table__last"><span className="card-row" role="img" aria-label={`Kort i ${hits(last)} av de senaste ${last.length} matcherna`}>{last.map((value, index) => <i key={index} className={value ? 'is-card' : undefined} />)}</span></td>
                <td data-label="Med kort"><strong>{player.cards} av {player.matches}</strong></td>
                <td data-label="Senaste 5">{hits(player.last.slice(-5))} av {Math.min(5, player.last.length)}</td>
              </tr>
            );
          })}
        </tbody>
      </table> : <p className="habit-note">Ingen aktuell spelare får kort oftare än andra.</p>}
    </div>
  );
}

export function BookedNote() {
  return <p className="habit-note">Lagets senaste matcher, högst 20. Gult eller rött räknas en gång per match. Matcher då spelaren inte var med räknas som inget kort. <strong>Listan är inget speltips.</strong> Spelare som de här fick kort i 15 av 100 senare matcher, övriga i 9 av 100. Vi har inte jämfört med oddsen.</p>;
}

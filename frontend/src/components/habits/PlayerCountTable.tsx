import { useState } from 'react';
import { Link } from 'react-router-dom';
import { count } from '../../domain/count-bets';
import type { PlayerCounts } from '../../domain/habits';
import { Choice } from '../Choice';
import { POSITIONS } from './ShooterTable';

export type PlayerCount = 'fouls' | 'fouled' | 'tackles';
export interface PlayerCountRow { player: PlayerCounts; teamName?: string | null; teamKey?: string; note?: string; to?: string; /** Will not play. */ out?: boolean; }

const NAMES: Record<PlayerCount, string> = { fouls: 'Fouls', fouled: 'Blir foulad', tackles: 'Tacklingar' };
const sum = (values: number[]) => values.reduce((total, value) => total + value, 0);
const mean = (row: PlayerCountRow, stat: PlayerCount) => sum(row.player[stat]) / row.player.matches;
const over = (values: number[], line: number) => values.filter((value) => value > line).length;

export function sortPlayerCounts(rows: PlayerCountRow[], stat: PlayerCount, line: number): PlayerCountRow[] {
  const share = (row: PlayerCountRow) => over(row.player[stat], line) / row.player.matches;
  return [...rows].sort((a, b) => Number(a.out ?? false) - Number(b.out ?? false) || (line > 0.5 ? share(b) - share(a) : 0) || mean(b, stat) - mean(a, stat));
}

export function usePlayerCountChoice() {
  const [stat, onStat] = useState<PlayerCount>('fouls');
  const [line, onLine] = useState(0.5);
  return { stat, onStat, line, onLine };
}

export function PlayerCountChoice({ stat, onStat, line, onLine }: { stat: PlayerCount; onStat: (stat: PlayerCount) => void; line: number; onLine: (line: number) => void }) {
  return (
    <div className="shooter-choice">
      <Choice label="Vad som räknas" value={stat} onChange={onStat} options={Object.entries(NAMES) as [PlayerCount, string][]} />
      <Choice label="Lina" value={String(line)} onChange={(value) => onLine(Number(value))} options={[['0.5', 'Över 0,5'], ['1.5', 'Över 1,5'], ['2.5', 'Över 2,5']]} />
    </div>
  );
}

export function PlayerCountTable({ rows, stat, line, title, tone, most }: { rows: PlayerCountRow[]; stat: PlayerCount; line: number; title?: string; tone?: 'home' | 'away'; most?: number }) {
  const label = `Över ${line.toLocaleString('sv-SE')}`;
  return (
    <div className={`bet-table bet-table--stack shooter-table${tone === 'away' ? ' shooter-table--away' : ''}`}>
      {title && <h3 className={tone && `team-dot team-dot--${tone}`}>{title}</h3>}
      <table>
        <thead><tr><th scope="col">Spelare</th><th scope="col">Senaste matcherna</th><th scope="col">Per match</th><th scope="col">{label}</th><th scope="col">Minuter</th></tr></thead>
        <tbody>
          {sortPlayerCounts(rows, stat, line).slice(0, most).map((row) => {
            const { player, teamName, teamKey, note, to, out } = row;
            const values = player[stat];
            return (
              <tr key={`${teamKey ?? ''}:${player.playerId}`} className={out ? 'is-out' : undefined}>
                <th scope="row">{player.name}<span>{teamKey ? <Link to={`/lag/${encodeURIComponent(teamKey)}`}>{teamName}</Link> : POSITIONS[player.position ?? ''] ?? ''}{note && (to ? <> · <Link to={to}>{note}</Link></> : ` · ${note}`)}</span></th>
                <td className="shooter-table__last">
                  <span className="last-ten" role="img" aria-label={`${NAMES[stat]} i de senaste matcherna, äldst först: ${values.join(', ')}`}>
                    {values.map((value, index) => <i key={index} className={value > line ? undefined : value ? 'is-short' : 'is-zero'} style={{ height: `${value ? Math.min(value, 6) * 4 + 3 : 2}px` }} title={`${value} på ${player.minutes[index]} minuter`} />)}
                  </span>
                </td>
                <td data-label="Per match"><strong>{count(mean(row, stat))}</strong></td>
                <td data-label={label}>{over(values, line)} av {player.matches}</td>
                <td data-label="Minuter">{Math.round(sum(player.minutes) / player.matches)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function PlayerCountNote() {
  return <p className="habit-note">Bara matcher som spelaren var med i, högst de tio senaste. Minuter är snittet i de matcherna. <strong>Det här är vad som har hänt, ingen prognos.</strong> Vi har inte testat om det håller i nästa match och inte jämfört med oddsen.</p>;
}

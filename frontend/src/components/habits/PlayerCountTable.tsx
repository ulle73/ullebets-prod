import { useState } from 'react';
import { Link } from 'react-router-dom';
import { count } from '../../domain/count-bets';
import { share as percentOf, type PlayerCounts } from '../../domain/habits';
import type { MeetingCount } from '../../domain/player-meeting';
import { Choice } from '../Choice';
import { POSITIONS } from './ShooterTable';

export type PlayerCount = 'fouls' | 'fouled' | 'tackles' | 'offsides' | 'keyPasses' | 'assists';
export interface PlayerCountRow { player: PlayerCounts; teamName?: string | null; teamKey?: string; note?: string; to?: string; /** Will not play. */ out?: boolean; /** Chance to go over the line in one certain match. */ chance?: number | null; }

const NAMES: Record<PlayerCount, string> = { fouls: 'Fouls', fouled: 'Blir foulad', tackles: 'Tacklingar', offsides: 'Offside', keyPasses: 'Passar till skott', assists: 'Assist' };
// In every profile. The others are offered once they have been counted.
const ALWAYS = ['fouls', 'fouled', 'tackles'];
const counts = (row: PlayerCountRow, stat: PlayerCount) => row.player[stat] ?? [];
const sum = (values: number[]) => values.reduce((total, value) => total + value, 0);
const mean = (row: PlayerCountRow, stat: PlayerCount) => sum(counts(row, stat)) / row.player.matches;
const over = (values: number[], line: number) => values.filter((value) => value > line).length;

export function sortPlayerCounts(rows: PlayerCountRow[], stat: PlayerCount, line: number): PlayerCountRow[] {
  const share = (row: PlayerCountRow) => over(counts(row, stat), line) / row.player.matches;
  return [...rows].sort((a, b) => Number(a.out ?? false) - Number(b.out ?? false) || (b.chance ?? 0) - (a.chance ?? 0) || (line > 0.5 ? share(b) - share(a) : 0) || mean(b, stat) - mean(a, stat));
}

export function usePlayerCountChoice(firstLine = 0.5) {
  const [stat, setStat] = useState<PlayerCount>('fouls');
  const [line, onLine] = useState(firstLine);
  // Two offsides by the same player are rare: 1 in 50.
  return { stat, onStat: (next: PlayerCount) => { setStat(next); if (next === 'offsides') onLine(0.5); }, line, onLine };
}

export function PlayerCountChoice({ stat, onStat, line, onLine, players }: { players: PlayerCounts[]; stat: PlayerCount; onStat: (stat: PlayerCount) => void; line: number; onLine: (line: number) => void }) {
  return (
    <div className="shooter-choice">
      <Choice label="Vad som räknas" value={stat} onChange={onStat} options={(Object.entries(NAMES) as [PlayerCount, string][]).filter(([key]) => ALWAYS.includes(key) || players.some((player) => player[key]))} />
      <Choice label="Lina" value={String(line)} onChange={(value) => onLine(Number(value))} options={[['0.5', 'Över 0,5'], ['1.5', 'Över 1,5'], ['2.5', 'Över 2,5']]} />
    </div>
  );
}

export function PlayerCountTable({ rows, stat, line, title, tone, most }: { rows: PlayerCountRow[]; stat: PlayerCount; line: number; title?: string; tone?: 'home' | 'away'; most?: number }) {
  const label = `Över ${line.toLocaleString('sv-SE')}`;
  const chances = rows.some((row) => row.chance != null);
  return (
    <div className={`bet-table bet-table--stack shooter-table${tone === 'away' ? ' shooter-table--away' : ''}`}>
      {title && <h3 className={tone && `team-dot team-dot--${tone}`}>{title}</h3>}
      <table>
        <thead><tr><th scope="col">Spelare</th><th scope="col">Senaste matcherna</th><th scope="col">Per match</th><th scope="col">{label}</th><th scope="col">Minuter</th>{chances && <th scope="col">Chans nu</th>}</tr></thead>
        <tbody>
          {sortPlayerCounts(rows, stat, line).slice(0, most).map((row) => {
            const { player, teamName, teamKey, note, to, out, chance } = row;
            const values = counts(row, stat);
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
                {chances && <td data-label="Chans nu">{chance != null && !out ? <strong>{percentOf(chance)}</strong> : '—'}</td>}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/** scripts/offline_v2/test_player_fouls.py, test_player_kinds.py and test_assists.py: over 0.5 for the fifth of the players expected to do most and least of it, in 965 later matches. */
const LASTS: Record<PlayerCount, [most: number, least: number, what: string]> = { fouls: [67, 26, 'gjorde minst en foul'], fouled: [67, 25, 'blev foulade minst en gång'], tackles: [78, 20, 'gjorde minst en tackling'],
  keyPasses: [72, 26, 'passade fram till minst ett skott'], assists: [14, 3, 'gjorde assist'], offsides: [24, 3, 'var offside minst en gång'] };

/** Test 5 in the same script: the 40 highest chances in each of 15 weeks, which is what the first page of the list shows. */
export function MeetingListNote({ stat }: { stat: 'fouls' | 'fouled' }) {
  const [real, expected] = stat === 'fouls' ? [45, 41] : [55, 55];
  return <p className="habit-note"><strong>Så gick det för toppen av listan:</strong> av de 40 spelare som låg högst varje vecka i höst {stat === 'fouls' ? `gjorde ${real} % minst två fouls` : `blev ${real} % foulade minst två gånger`}. Väntat var {expected} %. Listan är inga speltips, för vi har inte jämfört med oddsen. Chansen visas när lagets nästa match är inom en vecka. Startelvan är inte med här, så titta på matchen först.</p>;
}

/** What the opponent means for fouls, and what the chance is worth (scripts/offline_v2/test_player_meeting.py). */
export function MeetingNote({ stat }: { stat: MeetingCount }) {
  if (stat === 'offsides') return <p className="habit-note"><strong>Chans nu</strong> är chansen till minst en offside i matchen, om spelaren är med. Den räknar in motståndaren: vissa lag fångar anfallare i offside oftare än andra. Den har prövats på 948 matcher men inte jämförts med oddsen. Spelare med under 30 minuter per match får ingen chans, för där höll den inte.</p>;
  return <p className="habit-note"><strong>Chans nu</strong> är chansen till minst två i matchen, om spelaren är med. Den räknar in motståndaren: vissa lag foulas oftare och vissa foular mer. Den har prövats på 945 matcher. För andra linor och för tacklingar höll det inte tillräckligt bra, så där visar vi ingen chans. Inte heller för fouls av spelare med under 30 minuter i snitt.</p>;
}

export function PlayerCountNote({ stat }: { stat: PlayerCount }) {
  const [most, least, what] = LASTS[stat];
  return (
    <>
      {stat === 'fouls' && <p className="habit-note"><strong>Jämför inte direkt med Unibets odds på fouls.</strong> Deras gräns för en hel match låg i snitt 6 högre än antalet fouls i vår statistik, i 290 matcher. Troligen räknar de på ett annat sätt.</p>}
      {stat === 'assists' && <p className="habit-note"><strong>Titta hellre på Passar till skott.</strong> Det säger mer om vem som gör nästa assist än antalet assist gör.</p>}
      <p className="habit-note">Det brukar hålla i sig: av de spelare som väntades göra det mest var det {most} % som {what}, av dem som väntades göra det minst {least} %. Bara matcher som spelaren var med i, högst de tio senaste. Minuter är snittet i de matcherna.</p>
    </>
  );
}

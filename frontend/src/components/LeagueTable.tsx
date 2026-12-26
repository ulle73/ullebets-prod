import { ArrowDown, ArrowUp } from 'lucide-react';
import { useState } from 'react';
import type { HabitsLeague, LeagueStat } from '../domain/habits';
import { EntityLink } from './EntityLink';

const COLUMNS: [LeagueStat, string, string, boolean][] = [
  ['goals', 'Mål', 'Mål per match', false],
  ['over25', 'Över 2,5', 'Matcher med minst tre mål', true],
  ['bothScore', 'Båda gör mål', 'Matcher där båda lagen gör mål', true],
  ['homeWin', 'Hemmaseger', 'Matcher som hemmalaget vinner', true],
  ['draw', 'Oavgjort', 'Matcher som slutar oavgjort', true],
  ['totalShots', 'Skott', 'Skott per match', false],
  ['shotsOnGoal', 'Skott på mål', 'Skott på mål per match', false],
  ['cornerKicks', 'Hörnor', 'Hörnor per match', false],
  ['yellowCards', 'Gula kort', 'Gula kort per match', false],
  ['fouls', 'Fouls', 'Fouls per match', false],
];
const shown = (key: LeagueStat, value: number, share: boolean) => {
  if (share) return `${Math.round(100 * value)} %`;
  const digits = key === 'goals' ? 2 : 1; // most leagues are within a tenth of a goal
  return value.toLocaleString('sv-SE', { minimumFractionDigits: digits, maximumFractionDigits: digits });
};
const month = (date: string) => new Date(`${date}T12:00:00Z`).toLocaleDateString('sv-SE', { month: 'short', year: 'numeric' });

/** The leagues side by side, both teams together. */
export function LeagueTable({ leagues }: { leagues: HabitsLeague[] }) {
  const [sort, setSort] = useState<{ key: LeagueStat; high: boolean }>({ key: 'goals', high: true });
  const value = (league: HabitsLeague) => league.numbers?.stats[sort.key]?.value ?? (sort.high ? -Infinity : Infinity);
  const rows = leagues.filter((league) => league.numbers).sort((a, b) => (sort.high ? value(b) - value(a) : value(a) - value(b)));
  return (
    <>
      <div className="bet-table habit-grid league-grid">
        <table>
          <thead><tr><th scope="col">Liga</th>{COLUMNS.map(([key, short, label]) => {
            const active = sort.key === key;
            const Arrow = sort.high ? ArrowDown : ArrowUp;
            return <th scope="col" key={key} aria-sort={active ? (sort.high ? 'descending' : 'ascending') : 'none'}><button type="button" title={label} onClick={() => setSort({ key, high: active ? !sort.high : true })}>{short}{active && <Arrow size={13} aria-hidden="true" />}</button></th>;
          })}</tr></thead>
          <tbody>
            {rows.map((league) => (
              <tr key={league.leagueKey}>
                <th scope="row"><EntityLink kind="league" id={league.leagueKey} className="league-grid__name">{league.leagueName ?? league.leagueKey}</EntityLink><span>{league.numbers!.matches} matcher sedan {month(league.numbers!.from)}</span></th>
                {COLUMNS.map(([key, , , share]) => {
                  const stat = league.numbers!.stats[key];
                  return <td key={key} className={`${stat?.clear === 1 ? 'is-high' : stat?.clear === -1 ? 'is-low' : ''}${sort.key === key ? ' is-sorted' : ''}`}>{stat ? shown(key, stat.value, share) : '—'}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="habit-note">Snitt per match för båda lagen tillsammans. Färgad siffra: tydligt högre (<span className="habit-key is-high">blå</span>) eller lägre (<span className="habit-key is-low">orange</span>) än snittet av de andra ligorna. Övriga skillnader kan vara slump. Tryck på en rubrik för att sortera.<span className="league-grid__drag"> Dra tabellen i sidled för att se fler siffror.</span></p>
      <p className="habit-note">En liga med många mål är inget speltips i sig. Unibet vet också om det och sätter linjen därefter.</p>
    </>
  );
}

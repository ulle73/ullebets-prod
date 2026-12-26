import { expectedGap, furthestFromChances, goalGap, zoneGroups, zoneSide, type Standings } from '../domain/standings';
import type { TeamSummary } from '../domain/types';
import { EntityLink } from './EntityLink';
import { TeamCrest } from './TeamCrest';

const signed = (value: number) => `${value > 0 ? '+' : value < 0 ? '−' : ''}${Math.abs(value)}`;

/** The league table, with the goal difference the chances were worth beside the real one. */
export function StandingsTable({ table, teams }: { table: Standings; teams: TeamSummary[] }) {
  const known = new Map(teams.map((team) => [team.teamKey, team]));
  const { above, below } = furthestFromChances(table.rows);
  const name = (key: string, fallback: string) => known.get(key)?.teamName ?? fallback;
  const docked = table.rows.filter((row) => row.points < 3 * row.won + row.drawn);
  return (
    <>
      <div className="bet-table standings">
        <table>
          <thead><tr>
            <th scope="col">Lag</th><th scope="col"><abbr title="Spelade matcher">S</abbr></th>
            <th scope="col" className="standings__wide"><abbr title="Vinster">V</abbr></th><th scope="col" className="standings__wide"><abbr title="Oavgjorda">O</abbr></th><th scope="col" className="standings__wide"><abbr title="Förluster">F</abbr></th>
            <th scope="col" className="standings__wide">Mål</th><th scope="col"><abbr title="Målskillnad">+/−</abbr></th>
            <th scope="col"><abbr title="Målskillnaden som lagets chanser var värda">Väntat</abbr></th><th scope="col"><abbr title="Poäng">P</abbr></th>
          </tr></thead>
          <tbody>
            {table.rows.map((row) => {
              const expected = expectedGap(row);
              const team = known.get(row.teamKey);
              return (
                <tr key={row.teamKey}>
                  <th scope="row"><span className="standings__team"><b className={zoneSide(row.zone) ? `is-${zoneSide(row.zone)}` : ''}>{row.position}</b><TeamCrest name={name(row.teamKey, row.teamName)} imageUrl={team?.teamImageUrl} teamId={team?.teamId} teamKey={row.teamKey} size="xs" /><EntityLink kind="team" id={row.teamKey}>{name(row.teamKey, row.teamName)}</EntityLink></span></th>
                  <td>{row.played}</td><td className="standings__wide">{row.won}</td><td className="standings__wide">{row.drawn}</td><td className="standings__wide">{row.lost}</td>
                  <td className="standings__wide">{row.scored}–{row.conceded}</td><td>{signed(goalGap(row))}</td>
                  <td className="standings__expected">{expected === null ? '—' : signed(Math.round(expected))}</td><td className="standings__points">{row.points}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <ul className="standings__zones" aria-label="Vad placeringarna ger">
        {zoneGroups(table.rows).map((group) => <li key={`${group.from}${group.name}`}><b className={`is-${group.side}`}>{group.from === group.to ? group.from : `${group.from}–${group.to}`}</b>{group.name}</li>)}
      </ul>
      <p className="habit-note">
        <strong>Väntat</strong> är målskillnaden som lagets chanser var värda.
        {above && ` ${name(above.row.teamKey, above.row.teamName)} ligger ${Math.round(above.gap)} mål över sina chanser.`}
        {below && ` ${name(below.row.teamKey, below.row.teamName)} ligger ${Math.round(-below.gap)} mål under.`}
        {(above || below) && ' En stor del av sådant brukar vara tur som inte håller i sig.'}
        {docked.map((row) => ` ${name(row.teamKey, row.teamName)} har ${3 * row.won + row.drawn - row.points} poängs avdrag.`)}
        {` Hämtad ${new Date(table.fetchedAt).toLocaleDateString('sv-SE', { day: 'numeric', month: 'long', timeZone: 'Europe/Stockholm' })}.`}
      </p>
    </>
  );
}

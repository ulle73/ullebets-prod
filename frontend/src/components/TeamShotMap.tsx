import { useState } from 'react';
import { ZONE_NAMES, zoneRows, type TeamShots } from '../domain/team-shots';
import { Choice } from './Choice';

const WIDE = 68;
const DEEP = 40;
const percent = (value: number) => `${Math.round(value * 100)}\u00a0%`;

/** Where a team shoots from, and where it gives away shots, in its last matches. */
export function TeamShotMap({ data, league, name }: { data: TeamShots; league: string | null | undefined; name: string }) {
  const [side, setSide] = useState<'own' | 'against'>('own');
  const shots = data[side];
  const against = side === 'against';
  const rows = zoneRows(shots, league, against);
  const goals = shots.filter((shot) => shot.kind === 'goal').length;
  const compared = rows.some((row) => row.usual !== null);
  return (
    <section id="skottplatser" className="team-section">
      <header><h2>Varifrån skotten kommer</h2><Choice label="Vems skott" value={side} onChange={setSide} options={[['own', 'Lagets skott'], ['against', 'Skott emot']]} /></header>
      <div className="team-shots">
        <figure className={`shot-half shot-half--${against ? 'away' : 'home'}`}>
          <svg viewBox={`0 0 ${WIDE} ${DEEP}`} role="img" aria-label={`${against ? `Skott mot ${name}` : `Skott av ${name}`}: ${shots.length} skott och ${goals} mål på ${data.matches} matcher`}>
            <g className="shot-half__lines">
              <path d="M.3 40V.3H67.7V40" /><path d="M13.8 .3V16.5H54.2V.3" /><path d="M24.8 .3V5.5H43.2V.3" /><path d="M26.7 16.5A9.15 9.15 0 0 0 41.3 16.5" />
              <path className="shot-half__goal" d="M30.3 .3H37.7" />
              <path className="team-shots__side" d="M27.2 .3V40M40.8 .3V40" />
            </g>
            {[...shots].sort((a, b) => Number(a.kind === 'goal') - Number(b.kind === 'goal')).map((shot, index) => (
              <circle key={index} cx={(shot.y / 100) * WIDE} cy={Math.min(DEEP - 1, shot.x * 1.05)} r={shot.kind === 'goal' ? .95 : .7} className={shot.kind === 'goal' ? 'is-goal' : undefined} />
            ))}
          </svg>
          <p className="match-shots__key"><span><i className="is-goal" />{goals} mål</span><span><i />{shots.length - goals} andra skott</span><span>{data.matches} senaste matcherna</span></p>
        </figure>
        <div>
          <table className="team-shots__zones">
            <thead><tr><th scope="col"><span className="sr-only">Plats</span></th><th scope="col">{against ? 'Emot' : 'Laget'}</th>{compared && <th scope="col">Ligan</th>}</tr></thead>
            <tbody>{rows.map((row) => (
              <tr key={row.zone}><th scope="row">{ZONE_NAMES[row.zone]}{row.stands && <span>{row.share > row.usual! ? 'Mer än vanligt' : 'Mindre än vanligt'}</span>}</th><td>{percent(row.share)}</td>{compared && <td>{row.usual === null ? '–' : percent(row.usual)}</td>}</tr>
            ))}</tbody>
          </table>
          <p className="habit-note">{against
            ? 'Vilken sida skotten kommer från visar vi inte i siffror. Vi har testat, och det säger inget om nästa match. Avståndet säger lite.'
            : 'Det här är en vana, men en svag. Ungefär en fjärdedel av skillnaden mot ligan brukar synas i nästa match.'} Straffar är inte med.</p>
        </div>
      </div>
    </section>
  );
}

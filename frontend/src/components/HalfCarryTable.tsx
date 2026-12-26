import { useState } from 'react';
import { HALF_CARRY } from '../domain/half-carry';
import { Choice } from './Choice';

type Kind = 'most' | 'fewest';
const one = (value: number) => value.toLocaleString('sv-SE', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

/** What the second half gave after a first half with unusually many or few. */
export function HalfCarryTable() {
  const [kind, setKind] = useState<Kind>('most');
  return (
    <>
      <Choice label="Första halvlek hade" value={kind} onChange={setKind} options={[['most', 'Ovanligt många'], ['fewest', 'Ovanligt få']]} />
      <p className="habit-note leads-answer"><strong>Räkna inte med en repris.</strong> Efter paus blir det nästan som vanligt för lagen, hur första halvlek än såg ut. Dubbla alltså inte siffrorna från första halvlek.</p>
      <div className="bet-table bet-table--stack after-spell half-carry">
        <table>
          <thead><tr><th scope="col">Båda lagen</th><th scope="col">Före paus</th><th scope="col">Efter paus</th><th scope="col">Av 10 extra följer med</th></tr></thead>
          <tbody>
            {HALF_CARRY.map((row) => {
              const group = row[kind];
              return (
                <tr key={row.name}>
                  <th scope="row">{row.name}</th>
                  <td data-label="Före paus"><strong>{one(group.first)}</strong><small>normalt {one(group.firstNormal)}</small></td>
                  <td data-label="Efter paus"><strong>{one(group.second)}</strong><small>normalt {one(group.secondNormal)}</small></td>
                  <td data-label="Av 10 extra"><strong>{row.follows === 'no' ? 'Inga' : one(row.ofTen)}</strong>{row.follows === 'unsure' && <small>kan vara slump</small>}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="habit-note">Raderna visar den femtedel av matcherna som hade {kind === 'most' ? 'flest' : 'minst antal'} före paus, jämfört med vad just de lagen brukar ha. ”Av 10 extra följer med” betyder: kom det 10 fler än vanligt före paus, så många fler än vanligt kom det efter. Det fungerar likadant åt andra hållet.</p>
      <p className="habit-note">Räknat den 26 december 2026 på 1&nbsp;789 matcher i alla nio ligor, oavsett ställning och röda kort. Vi har inte sparat Unibets liveodds, så vi vet inte om de rör sig för mycket efter en ovanlig första halvlek.</p>
    </>
  );
}

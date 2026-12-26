import { useEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { ODDS_KINDS, ODDS_SIZE, type OddsKind } from '../domain/odds-size';
import { count } from '../domain/count-bets';
import { Choice } from './Choice';

const most = 100 - Math.min(...Object.values(ODDS_SIZE).flat().map((row) => row.back));

/** What was lost on short and on long odds. */
export function OddsSize() {
  const [kind, setKind] = useState<OddsKind>('all');
  const { hash } = useLocation();
  const part = useRef<HTMLElement>(null);
  useEffect(() => {
    if (hash === '#odds-size') part.current?.scrollIntoView?.();
  }, [hash]);
  return (
    <section className="odds-size" ref={part} aria-labelledby="odds-size">
      <h2 id="odds-size">Låga eller höga odds?</h2>
      <p>Höga odds kostar mest. Så mycket hade du förlorat om du satsat lika mycket på alla spel, utan att välja.</p>
      <Choice label="Sorts spel" value={kind} options={ODDS_KINDS} onChange={setKind} />
      <div className="bet-table unibet-fees">
        <table>
          <thead><tr><th scope="col">Odds</th><th scope="col">Förlorat av 100 kr</th></tr></thead>
          <tbody>
            {ODDS_SIZE[kind].map((row) => (
              <tr key={row.name}>
                <th scope="row">{row.name}<span>{Math.round(row.won)} av 100 gick in</span></th>
                <td><div><i aria-hidden="true"><b style={{ width: `${(100 * (100 - row.back)) / most}%` }} /></i><strong>{count(100 - row.back)} kr</strong></div></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="habit-note">Inget av stegen gick plus. Låga odds är alltså billigare, inte lönsamma. För 1X2 och skott för sig kan vi inte säga säkert att låga odds är bättre, men de är med i Alla spel.</p>
      <p className="habit-note">Räknat på Unibets sista sparade odds före avspark i 626 matcher från slutet av juli till 26 december 2026. Mål är över och under i matchen och per lag samt båda lagen gör mål. Hörnor är över och under i matchen och per lag.</p>
    </section>
  );
}

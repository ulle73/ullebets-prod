import { useEffect, useRef } from 'react';
import { useLocation } from 'react-router-dom';
import { count } from '../domain/count-bets';
import { share } from '../domain/habits';
import { RARE_EVENTS } from '../domain/rare-events';

const odds = (chance: number) => `odds ${count(1 / chance)}`;

/** How often a match has a penalty and a red card in each league, most penalties first. */
export function RareEventsTable() {
  const part = useRef<HTMLElement>(null);
  const { hash } = useLocation();
  // The table above is fetched first, so the browser itself finds nothing to jump to.
  useEffect(() => { if (hash === '#rare-events') part.current?.scrollIntoView?.(); }, [hash]);
  return (
    <section ref={part} className="added-time rare-events" aria-labelledby="rare-events">
      <h2 id="rare-events">Straff och rött kort i matchen</h2>
      <p className="habit-note leads-answer"><strong>Ligan spelar roll. För lagen hittade vi inget mönster.</strong> I Ligue 1 blir det straff i nästan var tredje match, i Premier League i knappt var femte. Lag som har fått många straffar fick inte säkert fler i nästa match.</p>
      <div className="bet-table after-spell">
        <table>
          <thead><tr><th scope="col">Liga</th><th scope="col">Straff</th><th scope="col">Rött kort</th></tr></thead>
          <tbody>
            {RARE_EVENTS.map((row) => (
              <tr key={row.leagueKey}>
                <th scope="row">{row.league}<span>{row.matches} matcher</span></th>
                <td><strong>{share(row.penalty)}</strong><small>{odds(row.penalty)}</small></td>
                <td><strong>{share(row.red)}</strong><small>{odds(row.red)}</small></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="habit-note">Chansen att det händer minst en gång i en match, för något av lagen. Oddset är där spelet går jämnt ut enligt vår räkning. Vi har dragit siffrorna en bit mot snittet, eftersom en del av skillnaden är slump. För straffar var det bättre än samma siffra för alla ligor på 715 senare matcher. För rött kort är vi mindre säkra. Vi har inte jämfört med spelbolagens odds.</p>
      <p className="habit-note">Räknat den 26 december 2026 på 1&nbsp;502 matcher. Championship och Eredivisie är inte med än.</p>
    </section>
  );
}

/** The same two chances for the league of one match. */
export function MatchRareEvents({ leagueKey }: { leagueKey: string | null }) {
  const row = RARE_EVENTS.find((one) => one.leagueKey === leagueKey);
  if (!row) return null;
  return (
    <section className="analytics-panel rare-events" aria-label="Straff och rött kort">
      <header className="analytics-section-title"><h2>Straff och rött kort</h2><span>{row.league}</span></header>
      <dl>
        <div><dt>Straff i matchen</dt><dd>{share(row.penalty)}<small>rättvist {odds(row.penalty)}</small></dd></div>
        <div><dt>Rött kort i matchen</dt><dd>{share(row.red)}<small>rättvist {odds(row.red)}</small></dd></div>
      </dl>
      <p className="habit-note">Så ofta händer det i ligan. Lagen är inte inräknade: vilka som har fått straffar och röda kort tidigare hjälpte inte i vårt test. Vi har inte jämfört med spelbolagens odds.</p>
    </section>
  );
}

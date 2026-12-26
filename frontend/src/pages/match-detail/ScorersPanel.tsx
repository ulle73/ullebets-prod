import { useState } from 'react';
import { useMatchPrices } from '../../data/queries';
import { odds, when } from '../../domain/count-bets';
import { scorerChance } from '../../domain/goal-bets';
import { share } from '../../domain/habits';

const FIRST = 8;

/** Who is likeliest to score, by Unibet's odds, with a chance tested on later matches. */
export function ScorersPanel({ matchKey }: { matchKey: string }) {
  const bets = useMatchPrices(matchKey).data?.goalBets;
  const [all, setAll] = useState(false);
  const players = bets?.scorers ?? [];
  if (!bets || !players.length) return null;
  const top = scorerChance(players[0]![1]);
  return (
    <section id="malskytt" className="analytics-panel goal-bets scorers" aria-label="Vem gör mål?">
      <header className="analytics-section-title"><h2>Vem gör mål?</h2></header>
      <p className="habit-note goal-bets__intro">Så ofta har spelare med liknande odds gjort mål <strong>när de startat</strong>. Oddsen hämtades {bets.fetchedAt ? when(bets.fetchedAt) : 'vid okänd tid'}.</p>
      <div className="bet-table goal-bets__table">
        <table>
          <thead><tr><th scope="col">Spelare</th><th scope="col">Chans</th><th scope="col">Unibet</th></tr></thead>
          <tbody>
            {(all ? players : players.slice(0, FIRST)).map(([name, price]) => (
              <tr key={name}>
                <th scope="row">{name}<i className="scorers__bar" aria-hidden="true" style={{ width: `${Math.round(100 * scorerChance(price) / top)}%` }} /></th>
                <td><strong>{share(scorerChance(price))}</strong></td>
                <td>{odds(price)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {players.length > FIRST && !all && <button type="button" className="builder-more" onClick={() => setAll(true)}>Visa alla {players.length}</button>}
      <p className="habit-note"><strong>Kolla om spelaren startar.</strong> På odds under 3 kom 79 kr av 100 tillbaka på spelare som startade, men bara 37 på dem som byttes in. Kommer spelaren inte in alls får du tillbaka insatsen. Räknat på 621 matcher, oftast med odds från innan startelvan var känd.</p>
    </section>
  );
}

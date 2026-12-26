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
      <p className="habit-note goal-bets__intro">Så ofta har spelare med samma odds gjort mål. Oddsen hämtades {bets.fetchedAt ? when(bets.fetchedAt) : 'vid okänd tid'}.</p>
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
      <p className="habit-note">Chansen räknar med att spelaren kan bli kvar på bänken, så den är högre för den som startar. <strong>Målskytt är ett dyrt spel.</strong> På odds under 3 kom 61–69 kr av 100 tillbaka i 636 matcher. Vi har inte hittat något sätt att gå plus på det.</p>
    </section>
  );
}

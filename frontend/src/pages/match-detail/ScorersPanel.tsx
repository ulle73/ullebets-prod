import { useState } from 'react';
import { Choice } from '../../components/Choice';
import { useMatchPrices } from '../../data/queries';
import { odds, when } from '../../domain/count-bets';
import { playerChance, type PlayerBet } from '../../domain/goal-bets';
import { share } from '../../domain/habits';

const FIRST = 8;
/** What came back of 100 on those who started and those who came on: scripts/offline_v2/test_shooter_prices_exact.py and test_assists.py. */
const BETS: { bet: PlayerBet; name: string; done: string; back: string }[] = [
  { bet: 'scorers', name: 'Mål', done: 'gjort mål', back: 'På odds under 3 kom 79 kr av 100 tillbaka på spelare som startade, men bara 37 på dem som byttes in.' },
  { bet: 'assists', name: 'Assist', done: 'gjort en assist', back: 'Assist är det sämsta spelarspelet vi har räknat på: 48 kr av 100 kom tillbaka på spelare som startade och 22 på dem som byttes in.' },
  { bet: 'involved', name: 'Mål eller assist', done: 'gjort mål eller assist', back: 'Av 100 kr kom 61 tillbaka på spelare som startade, men bara 27 på dem som byttes in.' },
];

/** Who is likeliest to score or give an assist, by Unibet's odds, with a chance tested on later matches. */
export function ScorersPanel({ matchKey }: { matchKey: string }) {
  const bets = useMatchPrices(matchKey).data?.goalBets;
  const [chosen, setChosen] = useState<PlayerBet>('scorers');
  const [all, setAll] = useState(false);
  const offered = BETS.filter(({ bet }) => bets?.[bet]?.length);
  const shown = offered.find(({ bet }) => bet === chosen) ?? offered[0];
  if (!bets || !shown) return null;
  const players = bets[shown.bet]!;
  const chance = (price: number) => playerChance(shown.bet, price);
  const title = offered.length > 1 ? 'Vem gör mål eller assist?' : 'Vem gör mål?';
  return (
    <section id="malskytt" className="analytics-panel goal-bets scorers" aria-label={title}>
      <header className="analytics-section-title"><h2>{title}</h2>{offered.length > 1 && <Choice label="Vad spelaren ska göra" value={shown.bet} onChange={setChosen} options={offered.map(({ bet, name }) => [bet, name])} />}</header>
      <p className="habit-note goal-bets__intro">Så ofta har spelare med liknande odds {shown.done} <strong>när de startat</strong>. Oddsen hämtades {bets.fetchedAt ? when(bets.fetchedAt) : 'vid okänd tid'}.</p>
      <div className="bet-table goal-bets__table">
        <table>
          <thead><tr><th scope="col">Spelare</th><th scope="col">Chans</th><th scope="col">Unibet</th></tr></thead>
          <tbody>
            {(all ? players : players.slice(0, FIRST)).map(([name, price]) => (
              <tr key={name}>
                <th scope="row">{name}<i className="scorers__bar" aria-hidden="true" style={{ width: `${Math.round(100 * chance(price) / chance(players[0]![1]))}%` }} /></th>
                <td><strong>{share(chance(price))}</strong></td>
                <td>{odds(price)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {players.length > FIRST && !all && <button type="button" className="builder-more" onClick={() => setAll(true)}>Visa alla {players.length}</button>}
      <p className="habit-note"><strong>Kolla om spelaren startar.</strong> {shown.back} Kommer spelaren inte in alls får du tillbaka insatsen. Räknat på 621 matcher, oftast med odds från innan startelvan var känd.</p>
    </section>
  );
}

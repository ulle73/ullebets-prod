import { Link } from 'react-router-dom';
import { percent, when, type LeaderboardModel, type LeaderboardResponse, type StakeComparison } from '../domain/count-bets';
import { modelNames } from './model-names';

const verdicts = {
  early: 'För tidigt att säga.', better: 'Insats efter värde är bättre.', even: 'Ingen säker skillnad.', worse: 'Insats efter värde är sämre.',
};

const graded = (bets: number) => `${bets} ${bets === 1 ? 'rättat' : 'rättade'} spel`;

function Cells({ label, found }: { label: string; found: StakeComparison }) {
  const ahead = found.flat === null || found.value === null || Math.abs(found.value - found.flat) < 0.0005 ? null : found.value > found.flat;
  return (
    <>
      <td data-label={`${label}, fast`}>{percent(found.flat)}</td>
      <td data-label={`${label}, efter värde`} className="stakes-value">{percent(found.value)}{ahead !== null && <small className={ahead ? 'is-better' : 'is-worse'}>{ahead ? 'bättre' : 'sämre'}</small>}</td>
    </>
  );
}

/** One unit on every bet beside more on the bets worth more. The bets are the same. */
export function StakesByValue({ data }: { data: LeaderboardResponse }) {
  const { from, needed, per, most, verdict, all } = data.stakes;
  const rows = data.models.filter((row) => row.stakes.profit.bets > 0);
  if (!rows.length) return null;
  const name = (row: LeaderboardModel) => modelNames[row.model];
  return (
    <>
      <h3 className="stakes-title">Fast insats mot insats efter värde</h3>
      <p className="bets-trained">{`Samma spel, två sätt att satsa. Fast är 1 enhet på varje spel. Efter värde är 1 enhet för varje ${Math.round(per * 100)} % som modellen säger att spelet är värt, högst ${most} enheter. Siffrorna är vinst per satsad enhet, så att sätten går att jämföra.`}</p>
      {verdict && <p className="bets-trained"><strong>{verdicts[verdict.status]}</strong> {`${verdict.bets} av ${needed} spel är räknade, från matcher efter ${when(from)}. Domen sätts en gång, på alla modeller ihop.`}</p>}
      <div className="bet-table bet-table--stack leaderboard stakes-table">
        <table aria-label="Fast insats mot insats efter värde">
          <thead>
            <tr><th scope="col">Modell</th><th scope="col">Resultat, fast</th><th scope="col">Resultat, efter värde</th><th scope="col">Värde mot sista oddset, fast</th><th scope="col">Värde mot sista oddset, efter värde</th></tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.model}>
                <th scope="row"><Link to={`/spel?${name(row)[2]}`}>{name(row)[0]}</Link><span>{graded(row.stakes.profit.bets)}</span></th>
                <Cells label="Resultat" found={row.stakes.profit} /><Cells label="Värde" found={row.stakes.worth} />
              </tr>
            ))}
            <tr className="stakes-all"><th scope="row">Alla ihop<span>{graded(all.profit.bets)}</span></th><Cells label="Resultat" found={all.profit} /><Cells label="Värde" found={all.worth} /></tr>
          </tbody>
        </table>
      </div>
      <p className="bets-explain">”Bättre” betyder att insats efter värde gick bättre än fast insats, inte att spelen gick plus. På 605 gamla spel blev minuset mot sista oddset lite mindre, men insatsen gör inte ett dåligt spel bra. ”Lås om oddset rör sig”, ”Två håller med” och ”Självjusterande” har mest samma spel som andra modeller, så de räknas inte i ”Alla ihop”.</p>
    </>
  );
}

import { before, betTitle, count, groupBy, matchName, odds, outcome, percent, pick, stageNames, units, when, type CountBet } from '../domain/count-bets';
import { CountScale } from './CountScale';

function Badge({ bet }: { bet: CountBet }) {
  if (bet.status === 'won') return <span className="bet-badge bet-badge--won">Vinst {units(bet.profit)}</span>;
  if (bet.status === 'lost') return <span className="bet-badge bet-badge--lost">Förlust {units(bet.profit)}</span>;
  if (bet.status === 'waiting') return <span className="bet-badge">Väntar på rättning</span>;
  return <span className="bet-badge bet-badge--played">{bet.preliminary ? 'Preliminärt' : `Spelat ${when(bet.placedAt)}`}</span>;
}

const target = (bet: CountBet) => (bet.scope === 'all' ? 'Hela matchen' : bet.scope === 'home' ? bet.homeTeamName : bet.awayTeamName);

function BetRow({ bet }: { bet: CountBet }) {
  const graded = bet.profit !== null;
  return (
    <article className="bet-row" aria-label={`${betTitle(bet)}, ${matchName(bet)}`}>
      <div className="bet-row__head">
        <p><strong>{pick(bet)}</strong><span>{target(bet)} · {stageNames[bet.stage].toLowerCase()}, {before(bet.minutesBefore)}</span></p>
        <span className="bet-row__odds">{odds(bet.odds)}</span>
        <Badge bet={bet} />
      </div>
      <CountScale bet={bet} />
      <dl>
        <div className="is-ours"><dt>{graded ? 'Vi trodde' : 'Vi tror'}</dt><dd>{count(bet.expected)}</dd></div>
        <div className="is-market"><dt>{graded ? 'Unibet trodde' : 'Unibet tror'}</dt><dd>{count(bet.marketExpected)}</dd></div>
        <div><dt>Vår EV</dt><dd>{percent(bet.ev)}</dd></div>
        <div><dt>{graded ? 'Det blev' : 'Utfall'}</dt><dd>{graded ? outcome(bet) : 'Väntar'}</dd></div>
      </dl>
      {bet.closingOdds !== null && <p className="bet-row__note">{bet.odds > bet.closingOdds ? 'Vi slog sista oddset' : bet.odds < bet.closingOdds ? 'Sista oddset var bättre' : 'Sista oddset var detsamma'}: {odds(bet.odds)} mot {odds(bet.closingOdds)}.</p>}
      {bet.preliminary && <p className="bet-row__note">Oddset togs {bet.minutesBefore} min före start. Kommer ett senare odds före avspark gäller det i stället.</p>}
    </article>
  );
}

/** The newest bet in full for every statistic, and all bets in time order when there are several. */
export function BetGroup({ bets }: { bets: CountBet[] }) {
  return groupBy(bets, (bet) => bet.stat).map(([stat, group]) => {
    const rows = [...group].sort((a, b) => b.minutesBefore - a.minutesBefore);
    return (
      <div className="bet-group" key={stat}>
        <BetRow bet={rows[rows.length - 1]!} />
        {rows.length > 1 && (
          <table className="bet-times" aria-label="Spel vid varje tid">
            <thead><tr><th scope="col">När vi spelade</th><th scope="col">Spel</th><th scope="col">Odds</th><th scope="col">Vår EV</th><th scope="col">Resultat</th></tr></thead>
            <tbody>
              {rows.map((bet) => (
                <tr key={bet.id}>
                  <th scope="row">{stageNames[bet.stage]}<span>{before(bet.minutesBefore)}</span></th>
                  <td>{bet.side === 'over' ? 'Över' : 'Under'} {bet.line.toLocaleString('sv-SE')}<span>{target(bet)}</span></td>
                  <td>{odds(bet.odds)}</td><td>{percent(bet.ev)}</td>
                  <td className={bet.status === 'won' ? 'is-won' : bet.status === 'lost' ? 'is-lost' : undefined}>{bet.profit === null ? 'Väntar' : units(bet.profit)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    );
  });
}

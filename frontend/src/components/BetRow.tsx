import { isNew } from '../data/last-visit';
import { betOfferKey } from '../domain/prices';
import { before, betTitle, bookNames, bookOf, count, groupBy, matchName, modelNames, modelOrder, odds, outcome, percent, pick, stageNames, strengthNames, strengthOf, units, when, type CountBet } from '../domain/count-bets';
import { CountScale } from './CountScale';
import { OddsPeek } from './OddsMoves';

function Badge({ bet }: { bet: CountBet }) {
  if (bet.status === 'won') return <span className="bet-badge bet-badge--won">Vinst {units(bet.profit)}</span>;
  if (bet.status === 'lost') return <span className="bet-badge bet-badge--lost">Förlust {units(bet.profit)}</span>;
  if (bet.status === 'waiting') return <span className="bet-badge">Väntar på rättning</span>;
  return <span className="bet-badge bet-badge--played">Spelat {when(bet.placedAt)}</span>;
}

const target = (bet: CountBet) => (bet.scope === 'all' ? 'Hela matchen' : bet.scope === 'home' ? bet.homeTeamName : bet.awayTeamName);

/** Small label beside the EV. Bets from today's model have none. */
export function StrengthLabel({ bet }: { bet: CountBet }) {
  const strength = strengthOf(bet);
  return strength && <span className={`bet-strength is-${strength}`}>{strengthNames[strength]}</span>;
}

/** A bet made after the visitor was here last. */
export const NewLabel = () => <span className="bet-strength is-new">Nytt</span>;

/** The odds we got. Point at them to see how they have moved, with our bet marked. Only Unibet's moves are stored, so bet365's odds stand alone. */
export function BetOdds({ bet }: { bet: CountBet }) {
  if (bookOf(bet) !== 'unibet') return <>{odds(bet.odds)}</>;
  return <OddsPeek value={bet.odds} title={betTitle(bet)} matchKey={bet.matchKey} offerKey={betOfferKey(bet)} side={bet.side} placedAt={bet.placedAt} />;
}

function BetRow({ bet, showModel, since }: { bet: CountBet; showModel: boolean; since: number | null }) {
  const graded = bet.profit !== null;
  return (
    <article className="bet-row" aria-label={`${betTitle(bet)}, ${matchName(bet)}`}>
      <div className="bet-row__head">
        <p><strong>{pick(bet)}{isNew(bet.placedAt, since) && <> <NewLabel /></>}</strong><span>{showModel && `${modelNames[bet.model]} · `}{target(bet)} · {(bet.stage === 'first' || bet.stage === 'last') && `${stageNames[bet.stage].toLowerCase()}, `}{before(bet.minutesBefore)}</span></p>
        <span className="bet-row__odds"><BetOdds bet={bet} /></span>
        <Badge bet={bet} />
      </div>
      <CountScale bet={bet} />
      <dl className={graded ? 'is-graded' : undefined}>
        <div className="is-ours"><dt>{graded ? 'Vi trodde' : 'Vi tror'}</dt><dd>{count(bet.expected)}</dd></div>
        <div className="is-market"><dt>{bookNames[bookOf(bet)]} {graded ? 'trodde' : 'tror'}</dt><dd>{count(bet.marketExpected)}</dd></div>
        <div><dt>Vår EV</dt><dd>{percent(bet.ev)}</dd></div>
        {graded && <div><dt>Det blev</dt><dd>{outcome(bet)}</dd></div>}
      </dl>
      {strengthOf(bet) && <p className="bet-row__note"><StrengthLabel bet={bet} /> {percent(bet.safeEv ?? null)} om vi bara har rätt till tre fjärdedelar.</p>}
      {bet.closingOdds !== null && <p className="bet-row__note">{bet.odds > bet.closingOdds ? 'Vi slog sista oddset' : bet.odds < bet.closingOdds ? 'Sista oddset var bättre' : 'Sista oddset var detsamma'}: {odds(bet.odds)} mot {odds(bet.closingOdds)}.</p>}
    </article>
  );
}

/** From the lowest odds we took to the highest. Odds on different lines are not compared: that would look like the price had moved. */
function placedAt(bets: CountBet[]): string {
  if (new Set(bets.map((bet) => `${bet.scope} ${bet.side} ${bet.line}`)).size > 1) return `Lagt ${bets.length} gånger, på olika gränser`;
  const taken = bets.map((bet) => bet.odds);
  const [low, high] = [Math.min(...taken), Math.max(...taken)];
  return `Lagt ${bets.length} gånger, odds ${low === high ? odds(low) : `${odds(low)}–${odds(high)}`}`;
}

/** The newest bet in full for every statistic, and all bets in time order when there are several. */
export function BetGroup({ bets, since = null }: { bets: CountBet[]; since?: number | null }) {
  const showModel = new Set(bets.map((bet) => bet.model)).size > 1;
  const ordered = [...bets].sort((a, b) => modelOrder.indexOf(a.model) - modelOrder.indexOf(b.model));
  return groupBy(ordered, (bet) => `${bet.stat} ${bet.model}`).map(([stat, group]) => {
    const rows = [...group].sort((a, b) => b.minutesBefore - a.minutesBefore);
    return (
      <div className="bet-group" key={stat}>
        <BetRow bet={rows[rows.length - 1]!} showModel={showModel} since={since} />
        {rows.length > 1 && (
          <details className="bet-history" open={!window.matchMedia?.('(max-width:620px)').matches}>
            <summary>{placedAt(rows)}</summary>
            <table className="bet-times" aria-label="Spel vid varje tid">
              <thead><tr><th scope="col">När vi spelade</th><th scope="col">Spel</th><th scope="col">Odds</th><th scope="col">Vår EV</th><th scope="col">Resultat</th></tr></thead>
              <tbody>
                {rows.map((bet) => (
                  <tr key={bet.id}>
                    <th scope="row">{stageNames[bet.stage]}<span>{before(bet.minutesBefore)}</span></th>
                    <td>{bet.side === 'over' ? 'Över' : 'Under'}{'\u00a0'}{bet.line.toLocaleString('sv-SE')}<span>{target(bet)}</span></td>
                    <td><BetOdds bet={bet} /></td><td>{percent(bet.ev)}<StrengthLabel bet={bet} /></td>
                    <td className={bet.status === 'won' ? 'is-won' : bet.status === 'lost' ? 'is-lost' : undefined}>{bet.profit === null ? 'Väntar' : units(bet.profit)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        )}
      </div>
    );
  });
}

import { betTitle, count, matchName, odds, outcome, percent, pick, stageNames, units, when, type CountBet } from '../domain/count-bets';
import { CountScale } from './CountScale';

function Badge({ bet }: { bet: CountBet }) {
  if (bet.status === 'won') return <span className="bet-badge bet-badge--won">Vinst {units(bet.profit)}</span>;
  if (bet.status === 'lost') return <span className="bet-badge bet-badge--lost">Förlust {units(bet.profit)}</span>;
  if (bet.status === 'waiting') return <span className="bet-badge">Väntar på rättning</span>;
  return <span className="bet-badge bet-badge--played">{bet.preliminary ? 'Preliminärt' : `Spelat ${when(bet.placedAt)}`}</span>;
}

export function BetRow({ bet, showStage = false }: { bet: CountBet; showStage?: boolean }) {
  const graded = bet.profit !== null;
  return (
    <article className="bet-row" aria-label={`${betTitle(bet)}, ${matchName(bet)}`}>
      <div className="bet-row__head">
        <p><strong>{pick(bet)}</strong><span>{bet.scope === 'all' ? 'Hela matchen' : bet.scope === 'home' ? bet.homeTeamName : bet.awayTeamName}{showStage && ` · ${stageNames[bet.stage].toLowerCase()}`}</span></p>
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

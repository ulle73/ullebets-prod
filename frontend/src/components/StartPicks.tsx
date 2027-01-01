import { ExternalLink } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useMatchPrices } from '../data/queries';
import { betTitle, matchName, odds, pick, when, type ClosingTip } from '../domain/count-bets';
import { matchDetailPath } from '../domain/match-route';
import { betOfferKey, moves } from '../domain/prices';
import { OddsPeek } from './OddsMoves';

const target = (bet: ClosingTip) => (bet.scope === 'all' ? 'Hela matchen' : bet.scope === 'home' ? bet.homeTeamName : bet.awayTeamName);

/** A tip by the CLV model: the match, the odds, what the odds are now and the way to Unibet. */
export function FallingOdds({ tip }: { tip: ClosingTip }) {
  const prices = useMatchPrices(tip.matchKey);
  const line = prices.data?.lines[betOfferKey(tip)];
  // Odds are fetched a few times before kickoff, so the newest can be a day old. The time is always said.
  const last = moves(line?.history, tip.side).at(-1);
  const link = line?.links[tip.side] ?? prices.data?.eventUrl;
  return (
    <article className="start-pick" aria-label={`${betTitle(tip)}, ${matchName(tip)}`}>
      <p className="start-pick__match"><Link to={matchDetailPath(tip.matchKey)}>{matchName(tip)}</Link><time dateTime={tip.startTime}>{when(tip.startTime)}</time></p>
      <div className="start-pick__head">
        <p><strong>{pick(tip)}</strong><span>{target(tip)}</span></p>
        <span className="bet-row__odds"><OddsPeek value={tip.odds} title={betTitle(tip)} matchKey={tip.matchKey} offerKey={betOfferKey(tip)} side={tip.side} /></span>
      </div>
      {last && <p className="start-pick__now">{last.odds === tip.odds ? `Oddset hämtades ${when(last.at)}.` : `Oddset var ${odds(last.odds)} ${when(last.at)}.`}</p>}
      {link && <p className="start-pick__foot"><a href={link} target="_blank" rel="noreferrer">Öppna hos Unibet <ExternalLink size={14} aria-hidden="true" /></a></p>}
    </article>
  );
}

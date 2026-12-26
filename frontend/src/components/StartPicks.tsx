import type { ReactNode } from 'react';
import { ExternalLink } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useMatchPrices } from '../data/queries';
import { betTitle, count, matchName, odds, percent, pick, when, type ClosingTip, type CountBet } from '../domain/count-bets';
import { matchDetailPath } from '../domain/match-route';
import { betOfferKey, moves } from '../domain/prices';
import { NewLabel, StrengthLabel } from './BetRow';
import { OddsPeek } from './OddsMoves';

type Pick = CountBet | ClosingTip;
const target = (bet: Pick) => (bet.scope === 'all' ? 'Hela matchen' : bet.scope === 'home' ? bet.homeTeamName : bet.awayTeamName);

/** One line to play: the match, the odds, what the odds are now and the way to Unibet. */
function PickCard({ bet, label, placedAt, chance, children }: { bet: Pick; label?: ReactNode; placedAt?: string; chance?: number; children?: ReactNode }) {
  const prices = useMatchPrices(bet.matchKey);
  const line = prices.data?.lines[betOfferKey(bet)];
  // Odds are fetched a few times before kickoff, so the newest can be a day old. The time is always said.
  const last = moves(line?.history, bet.side).at(-1);
  const other = prices.data?.otherLines?.rows.find((row) => row.statKey === bet.stat && row.scope === (bet.scope === 'all' ? 'total' : bet.scope) && row.line === bet.line)?.[bet.side];
  const link = line?.links[bet.side] ?? prices.data?.eventUrl;
  return (
    <article className="start-pick" aria-label={`${betTitle(bet)}, ${matchName(bet)}`}>
      <p className="start-pick__match"><Link to={matchDetailPath(bet.matchKey)}>{matchName(bet)}</Link><time dateTime={bet.startTime}>{when(bet.startTime)}</time></p>
      <div className="start-pick__head">
        <p><strong>{pick(bet)}</strong><span>{target(bet)}</span></p>
        <span className="bet-row__odds"><OddsPeek value={bet.odds} title={betTitle(bet)} matchKey={bet.matchKey} offerKey={betOfferKey(bet)} side={bet.side} {...(placedAt === undefined ? {} : { placedAt })} /></span>
      </div>
      {children}
      {last && (last.odds === bet.odds ? <p className="start-pick__now">Oddset hämtades {when(last.at)}.</p> : (
        <p className="start-pick__now">Oddset var {odds(last.odds)} {when(last.at)}{chance !== undefined && (chance * last.odds > 1 ? `, vår EV är då ${percent(chance * last.odds - 1)}` : '. Då är spelet inte plus längre')}.</p>
      ))}
      {chance !== undefined && <p className="start-pick__now">Modellen vill ha minst {odds(1 / chance)} i odds.{other && ` bet365 hade ${odds(other)} ${when(prices.data!.otherLines!.at)}.`}</p>}
      <p className="start-pick__foot">{label}{link && <a href={link} target="_blank" rel="noreferrer">Öppna hos Unibet <ExternalLink size={14} aria-hidden="true" /></a>}</p>
    </article>
  );
}

export function BestBet({ bet, fresh = false }: { bet: CountBet; fresh?: boolean }) {
  return (
    <PickCard bet={bet} label={<span className="start-pick__labels">{fresh && <NewLabel />}<StrengthLabel bet={bet} /></span>} placedAt={bet.placedAt} chance={bet.probability}>
      <dl>
        <div><dt>Vi tror</dt><dd>{count(bet.expected)}</dd></div>
        <div><dt>Unibet tror</dt><dd>{count(bet.marketExpected)}</dd></div>
        <div><dt>Vår EV</dt><dd className="is-won">{percent(bet.ev)}</dd></div>
      </dl>
    </PickCard>
  );
}

export const FallingOdds = ({ tip }: { tip: ClosingTip }) => <PickCard bet={tip} />;

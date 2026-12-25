import { StateNotice } from '../../components/StateNotice';
import { groupBy } from '../../domain/count-bets';
import { formatOdds } from '../../domain/formatters';
import type { MarketOffer } from '../../domain/types';
import type { MatchPeriod } from './view-model';

const NAMES: Record<string, string> = {
  totalShots: 'Skott', totalShotsOnGoal: 'Skott', shotsOnGoal: 'Skott på mål', cornerKicks: 'Hörnor', yellowCards: 'Kort', fouls: 'Frisparkar', offsides: 'Offside',
};
const SCOPES = ['total', 'all', 'home', 'away'];
const ORDER = Object.keys(NAMES);
const rank = (list: string[], value: string) => (list.includes(value) ? list.indexOf(value) : list.length);

function Lines({ title, offers }: { title: string; offers: MarketOffer[] }) {
  // Unibet offers no under on shots, so the column is only shown where it exists.
  const under = offers.some((offer) => offer.underOdds !== null);
  return (
    <table>
      <caption>{title}</caption>
      <thead><tr><th scope="col">Gräns</th><th scope="col">Över</th>{under && <th scope="col">Under</th>}</tr></thead>
      <tbody>
        {offers.map((offer, index) => (
          <tr key={offer.offerKey ?? index}>
            <th scope="row">{offer.line?.toLocaleString('sv-SE') ?? '—'}</th>
            <td>{offer.overOdds === null ? '—' : formatOdds(offer.overOdds)}</td>
            {under && <td>{offer.underOdds === null ? '—' : formatOdds(offer.underOdds)}</td>}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function MarketOdds({ offers, period, homeName, awayName }: { offers: MarketOffer[]; period: MatchPeriod; homeName: string; awayName: string }) {
  const rows = offers.filter((offer) => offer.period === period).sort((a, b) => rank(ORDER, a.statKey ?? '') - rank(ORDER, b.statKey ?? '')
    || rank(SCOPES, a.scope ?? '') - rank(SCOPES, b.scope ?? '') || (a.line ?? 0) - (b.line ?? 0));
  const target = (scope: string) => (scope === 'home' ? homeName : scope === 'away' ? awayName : 'Hela matchen');
  return (
    <section className="analytics-panel analytics-panel--padded">
      <header className="analytics-section-title"><h2>Unibets odds</h2></header>
      {rows.length ? groupBy(rows, (offer) => offer.statKey ?? '').map(([stat, group]) => (
        <section className="odds-group" key={stat} aria-label={NAMES[stat] ?? stat}>
          <h3>{NAMES[stat] ?? stat}</h3>
          <div>{groupBy(group, (offer) => offer.scope ?? '').map(([scope, lines]) => <Lines title={target(scope)} offers={lines} key={scope} />)}</div>
        </section>
      )) : <StateNotice state="empty" title="Inga odds" detail="Unibet har inte släppt odds för den här perioden, eller så har vi inte hämtat dem än." />}
    </section>
  );
}

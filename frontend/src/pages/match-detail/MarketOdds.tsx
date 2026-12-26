import { OddsPeek } from '../../components/OddsMoves';
import { StateNotice } from '../../components/StateNotice';
import { groupBy } from '../../domain/count-bets';
import type { MarketOffer } from '../../domain/types';
import type { MatchPeriod } from './view-model';

const NAMES: Record<string, string> = {
  totalShots: 'Skott', totalShotsOnGoal: 'Skott', shotsOnGoal: 'Skott på mål', cornerKicks: 'Hörnor', yellowCards: 'Kort', fouls: 'Frisparkar', offsides: 'Offside',
};
const SCOPES = ['total', 'all', 'home', 'away'];
const ORDER = Object.keys(NAMES);
const rank = (list: string[], value: string) => (list.includes(value) ? list.indexOf(value) : list.length);

function Lines({ title, offers, matchKey, stat }: { title: string; offers: MarketOffer[]; matchKey: string; stat: string }) {
  // Unibet offers no under on shots, so the column is only shown where it exists.
  const under = offers.some((offer) => offer.underOdds !== null);
  const price = (offer: MarketOffer, side: 'over' | 'under') => {
    const value = side === 'over' ? offer.overOdds : offer.underOdds;
    if (value === null) return '—';
    return <OddsPeek value={value} title={`${side === 'over' ? 'Över' : 'Under'} ${offer.line?.toLocaleString('sv-SE') ?? ''} ${stat.toLowerCase()} · ${title}`} matchKey={matchKey} offerKey={offer.offerKey ?? ''} side={side} />;
  };
  return (
    <table>
      <caption>{title}</caption>
      <thead><tr><th scope="col">Gräns</th><th scope="col">Över</th>{under && <th scope="col">Under</th>}</tr></thead>
      <tbody>
        {offers.map((offer, index) => (
          <tr key={offer.offerKey ?? index}>
            <th scope="row">{offer.line?.toLocaleString('sv-SE') ?? '—'}</th>
            <td>{price(offer, 'over')}</td>
            {under && <td>{price(offer, 'under')}</td>}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function MarketOdds({ matchKey, offers, period, homeName, awayName }: { matchKey: string; offers: MarketOffer[]; period: MatchPeriod; homeName: string; awayName: string }) {
  const rows = offers.filter((offer) => offer.period === period).sort((a, b) => rank(ORDER, a.statKey ?? '') - rank(ORDER, b.statKey ?? '')
    || rank(SCOPES, a.scope ?? '') - rank(SCOPES, b.scope ?? '') || (a.line ?? 0) - (b.line ?? 0));
  const target = (scope: string) => (scope === 'home' ? homeName : scope === 'away' ? awayName : 'Hela matchen');
  return (
    <section id="unibet" className="analytics-panel analytics-panel--padded" aria-label="Unibets odds">
      <header className="analytics-section-title odds-title"><h2>Unibets odds</h2><span>Välj ett odds för att se hur det rört sig</span></header>
      {rows.length ? groupBy(rows, (offer) => offer.statKey ?? '').map(([stat, group]) => (
        <section className="odds-group" key={stat} aria-label={NAMES[stat] ?? stat}>
          <h3>{NAMES[stat] ?? stat}</h3>
          <div>{groupBy(group, (offer) => offer.scope ?? '').map(([scope, lines]) => <Lines matchKey={matchKey} stat={NAMES[stat] ?? stat} title={target(scope)} offers={lines} key={scope} />)}</div>
        </section>
      )) : <StateNotice state="empty" title="Inga odds" detail="Unibet har inte släppt odds för den här perioden, eller så har vi inte hämtat dem än." />}
    </section>
  );
}

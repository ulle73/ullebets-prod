import { when } from '../../domain/count-bets';
import { share } from '../../domain/habits';
import type { MarketResult } from '../../domain/other-books';

/** Who the betting market thinks will win, as chances. */
export function MarketView({ result, homeName, awayName }: { result: MarketResult; homeName: string; awayName: string }) {
  const parts = [['home', homeName, result.home], ['draw', 'Oavgjort', result.draw], ['away', awayName, result.away]] as const;
  return (
    <div className="market-view">
      <h3>Så tror spelmarknaden</h3>
      <div className="market-view__bar" aria-hidden="true">{parts.map(([key, , chance]) => <i className={`is-${key}`} style={{ flexGrow: chance }} key={key} />)}</div>
      <dl>{parts.map(([key, name, chance]) => <div key={key}><dt>{name}</dt><dd>{share(chance)}</dd></div>)}</dl>
      <small>{result.over25 !== null && `Minst tre mål: ${share(result.over25)}. `}Räknat från odds {when(result.at)}, med spelbolagets avgift borttagen.</small>
    </div>
  );
}

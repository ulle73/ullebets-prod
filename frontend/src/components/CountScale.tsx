import { bookNames, bookOf, count, type CountBet } from '../domain/count-bets';

/** Where the bookmaker's line, both forecasts and the outcome lie on one axis. The same numbers stand as text beside it. */
export function CountScale({ bet }: { bet: CountBet }) {
  const values = [bet.line, bet.expected, bet.marketExpected, ...(bet.actual === null ? [] : [bet.actual])];
  const span = Math.max(Math.max(...values) - Math.min(...values), 2);
  const low = Math.max(0, Math.min(...values) - span * 0.35);
  const high = Math.max(...values) + span * 0.35;
  const at = (value: number) => `${((value - low) / (high - low)) * 100}%`;
  const label = `Gränsen är ${count(bet.line)}. Vi: ${count(bet.expected)}. ${bookNames[bookOf(bet)]}: ${count(bet.marketExpected)}.${bet.actual === null ? '' : ` Utfall: ${bet.actual}.`}`;
  return (
    <div className="count-scale" role="img" aria-label={label} title={label}>
      <span className="count-scale__win" style={bet.side === 'over' ? { left: at(bet.line), right: 0 } : { left: 0, width: at(bet.line) }} />
      <span className="count-scale__line" style={{ left: at(bet.line) }}><i>{count(bet.line)}</i></span>
      <span className="count-scale__dot count-scale__dot--market" style={{ left: at(bet.marketExpected) }} />
      <span className="count-scale__dot count-scale__dot--ours" style={{ left: at(bet.expected) }} />
      {bet.actual !== null && <span className={`count-scale__actual count-scale__actual--${bet.status}`} style={{ left: at(bet.actual) }}><i>{bet.actual}</i></span>}
    </div>
  );
}

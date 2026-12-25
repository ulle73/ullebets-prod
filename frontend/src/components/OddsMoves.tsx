import { useMatchPrices } from '../data/queries';
import { odds, percent, when } from '../domain/count-bets';
import { moves, type Move, type PriceSide } from '../domain/prices';
import { Peek } from './Peek';

const WIDTH = 284;
const HEIGHT = 112;
const PAD = { left: 10, right: 44, top: 14, bottom: 12 };

function Graph({ points, mark }: { points: Move[]; mark: number }) {
  const times = points.map((point) => Date.parse(point.at));
  const values = points.map((point) => point.odds);
  const [start, end] = [times[0]!, times[times.length - 1]!];
  const [low, high] = [Math.min(...values), Math.max(...values)];
  // A small move should look small, so the scale never gets tighter than five percent.
  const room = Math.max(high - low, high * 0.05);
  const middle = (high + low) / 2;
  const x = (time: number) => PAD.left + (end === start ? 0 : (time - start) / (end - start)) * (WIDTH - PAD.left - PAD.right);
  const y = (value: number) => PAD.top + (0.5 - (value - middle) / room) * (HEIGHT - PAD.top - PAD.bottom);
  const last = points.length - 1;
  return (
    <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className="moves-graph" aria-hidden="true">
      <line x1={PAD.left} x2={WIDTH - PAD.right} y1={y(values[0]!)} y2={y(values[0]!)} className="moves-graph__start" />
      <polyline points={points.map((point, i) => `${x(times[i]!)},${y(point.odds)}`).join(' ')} />
      {points.map((point, i) => <circle key={point.at} cx={x(times[i]!)} cy={y(point.odds)} r={i === mark ? 6 : 4} className={i === mark ? 'is-mark' : undefined} />)}
      <text x={x(times[last]!) + 10} y={y(values[last]!) + 5}>{odds(values[last]!)}</text>
    </svg>
  );
}

/** The odds at every capture, as a line and as numbers. */
export function OddsMoves({ matchKey, offerKey, side, placedOdds, placedBefore }: { matchKey: string; offerKey: string; side: PriceSide; placedOdds?: number; placedBefore?: string }) {
  const prices = useMatchPrices(matchKey);
  if (prices.isLoading) return <p className="peek__note">Hämtar oddsen…</p>;
  const points = moves(prices.data?.lines[offerKey]?.history, side);
  if (!points.length) return <p className="peek__note">{prices.isError ? 'Oddsen kunde inte hämtas.' : 'Vi har inga tidigare odds på linan.'}</p>;
  const first = points[0]!;
  const last = points[points.length - 1]!;
  const change = last.odds / first.odds - 1;
  // The bet was stored a few minutes after the odds it was placed on.
  const mark = placedBefore === undefined ? -1 : points.reduce((found, point, i) => (Date.parse(point.at) <= Date.parse(placedBefore) && point.odds === placedOdds ? i : found), -1);
  return (
    <div className="moves">
      <p className="moves__head"><strong>{points.length === 1 ? odds(last.odds) : `${odds(first.odds)} → ${odds(last.odds)}`}</strong>{points.length > 1 && <span>{change === 0 ? 'Samma odds' : percent(change)}</span>}</p>
      {points.length > 1 ? <Graph points={points} mark={mark} /> : <p className="peek__note">Vi har bara hämtat oddset en gång.</p>}
      <table>
        <tbody>{[...points].reverse().map((point) => (
          <tr key={point.at}><th scope="row">{when(point.at)}{points[mark] === point && <em>Här spelade vi</em>}</th><td>{odds(point.odds)}</td></tr>
        ))}</tbody>
      </table>
    </div>
  );
}

/** Odds that show how they have moved when you point at them. */
export function OddsPeek({ value, title, placedAt, ...line }: { value: number; title: string; matchKey: string; offerKey: string; side: PriceSide; placedAt?: string }) {
  return (
    <Peek label={`Så har oddset rört sig: ${title}`} content={<><h3>{title}</h3><OddsMoves {...line} {...(placedAt === undefined ? {} : { placedOdds: value, placedBefore: placedAt })} /></>}>
      {({ open, ...trigger }) => (
        <button type="button" className="odds-peek" aria-label={`Odds ${odds(value)}. Visa hur det rört sig`} {...trigger} onClick={(event) => open(event.currentTarget)}>{odds(value)}</button>
      )}
    </Peek>
  );
}

import { useState, type PointerEvent } from 'react';
import { percent, statNames, when, type ClosingPoint, type CountStat } from '../domain/count-bets';

const WIDTH = 1000;
const HEIGHT = 190;

/** How much better our odds were than the closing ones, added up tip by tip. Every graded tip counts, also those the list has no room for. */
export function ClosingCurve({ points, stat }: { points: ClosingPoint[]; stat: CountStat | null }) {
  const [active, setActive] = useState<number | null>(null);
  const rows = [{ at: '', total: 0 }, ...points];
  const totals = rows.map((point) => point.total);
  const low = Math.min(...totals);
  const high = Math.max(...totals);
  const pad = Math.max((high - low) * 0.12, 0.02);
  const x = (index: number) => (index / (rows.length - 1)) * WIDTH;
  const y = (value: number) => HEIGHT - ((value - low + pad) / (high - low + 2 * pad)) * HEIGHT;
  const move = (event: PointerEvent<HTMLDivElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    setActive(Math.max(0, Math.min(rows.length - 1, Math.round(((event.clientX - box.left) / box.width) * (rows.length - 1)))));
  };
  // The choice of bets can change while the pointer rests on the curve, and then there may be fewer points.
  const at = active === null ? rows.length - 1 : Math.min(active, rows.length - 1);
  const shown = rows[at]!;
  const name = stat ? statNames[stat] : 'Alla typer av spel';
  return (
    <figure className="result-curve" aria-label="Ihopräknat mot stängningsoddset">
      <figcaption>
        <span className="result-curve__key result-curve__key--closing">{name}, ihopräknat <strong>{percent(shown.total)}</strong></span>
        <span>I snitt per tips <strong>{percent(at ? shown.total / at : null)}</strong></span>
        <span className="result-curve__date">{active === null ? `${at} rättade tips` : at ? `Tips ${at} av ${points.length} · ${when(shown.at)}` : 'Start'}</span>
      </figcaption>
      <div className="result-curve__plot" onPointerMove={move} onPointerLeave={() => setActive(null)}>
        <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} preserveAspectRatio="none" role="img" aria-label={`${name}: ${percent(rows[rows.length - 1]!.total)} mot stängningsoddset på ${points.length} tips.`}>
          <line className="result-curve__zero" x1="0" x2={WIDTH} y1={y(0)} y2={y(0)} />
          <path className="result-curve__path result-curve__path--closing" d={rows.map((point, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(point.total).toFixed(1)}`).join('')} />
          {active !== null && <line className="result-curve__cursor" x1={x(at)} x2={x(at)} y1="0" y2={HEIGHT} />}
        </svg>
        <span className="result-curve__label" style={{ top: `${(y(0) / HEIGHT) * 100}%` }}>0 %</span>
      </div>
      <p className="result-curve__note">Varje tips lägger till så många procent som vårt odds var bättre än stängningsoddset, eller drar ifrån om det var sämre. Två tips på +5 % och −2 % blir +3 %. Unibets marginal är inte borträknad, så kurvan är inte vår vinst.</p>
    </figure>
  );
}

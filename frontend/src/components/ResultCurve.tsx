import { useState, type PointerEvent } from 'react';
import { units, when, type CountBetsResponse } from '../domain/count-bets';

const WIDTH = 1000;
const HEIGHT = 190;

/** Running result next to what our estimates promised and how much better our odds were than the last ones. The table below holds the same bets. */
export function ResultCurve({ points, noted = true }: { points: CountBetsResponse['curve']; /** False where the page explains the lines itself. */ noted?: boolean }) {
  const [active, setActive] = useState<number | null>(null);
  const rows = [{ at: '', profit: 0, expected: 0, closing: 0 }, ...points.map((p) => ({ ...p, closing: p.closing ?? 0 }))];
  // Bets at the last odds have nothing to be compared with, and then there is no line.
  const compared = rows.some((p) => p.closing !== 0);
  const values = rows.flatMap((p) => [p.profit, p.expected, p.closing]);
  const low = Math.min(0, ...values);
  const high = Math.max(0, ...values);
  const pad = Math.max((high - low) * 0.12, 0.2);
  const x = (index: number) => (index / (rows.length - 1)) * WIDTH;
  const y = (value: number) => HEIGHT - ((value - low + pad) / (high - low + 2 * pad)) * HEIGHT;
  const path = (key: 'profit' | 'expected' | 'closing') => rows.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p[key]).toFixed(1)}`).join('');
  const shown = active === null ? null : rows[active];
  const move = (event: PointerEvent<HTMLDivElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    setActive(Math.max(0, Math.min(rows.length - 1, Math.round(((event.clientX - box.left) / box.width) * (rows.length - 1)))));
  };
  const last = rows[rows.length - 1]!;
  return (
    <figure className="result-curve">
      <figcaption>
        <span className="result-curve__key result-curve__key--profit">Resultat <strong>{units((shown ?? last).profit)}</strong></span>
        <span className="result-curve__key result-curve__key--expected">Det vi räknade med <strong>{units((shown ?? last).expected)}</strong></span>
        {compared && <span className="result-curve__key result-curve__key--closing">Mot sista oddset <strong>{units((shown ?? last).closing)}</strong></span>}
        <span className="result-curve__date">{shown?.at ? when(shown.at) : 'Alla rättade spel'}</span>
      </figcaption>
      <div className="result-curve__plot" onPointerMove={move} onPointerLeave={() => setActive(null)}>
        <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} preserveAspectRatio="none" role="img" aria-label={`Resultat ${units(last.profit)}. Vi räknade med ${units(last.expected)}.${compared ? ` Mot sista oddset ${units(last.closing)}.` : ''}`}>
          <line className="result-curve__zero" x1="0" x2={WIDTH} y1={y(0)} y2={y(0)} />
          <path className="result-curve__path result-curve__path--expected" d={path('expected')} />
          {compared && <path className="result-curve__path result-curve__path--closing" d={path('closing')} />}
          <path className="result-curve__path result-curve__path--profit" d={path('profit')} />
          {active !== null && <line className="result-curve__cursor" x1={x(active)} x2={x(active)} y1="0" y2={HEIGHT} />}
        </svg>
        <span className="result-curve__label" style={{ top: `${(y(0) / HEIGHT) * 100}%` }}>0 u</span>
      </div>
      {noted && compared && <p className="result-curve__note">”Mot sista oddset” är hur mycket mer våra odds gav än de sista, ihopräknat. Bolagets avgift är inte borträknad, så linjen är inte vår vinst.</p>}
    </figure>
  );
}

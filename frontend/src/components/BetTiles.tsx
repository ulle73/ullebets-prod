import { closeNames, closeSides, percent, units, type CloseSide, type CountBetsResponse, type CountStage } from '../domain/count-bets';
import { MetricTile } from './MetricTile';
import { StakeResult } from './StakeNote';

/** How many of our odds were better, about the same, exactly the same and worse than the last ones, and what it adds up to. */
function CloseSplit({ split, sum, gain }: { split: Record<CloseSide, number>; /** In units. */ sum: number; gain: number }) {
  const shown = closeSides.filter((side) => split[side] > 0);
  return (
    <span className="close-split">
      <span className="close-split__bar" aria-hidden="true">{shown.map((side) => <span key={side} className={`is-${side}`} style={{ flexGrow: split[side] }} />)}</span>
      <span className="close-split__counts">{shown.map((side) => <span key={side} className={`close-${side}`}>{split[side]} {closeNames[side]}</span>)}</span>
      <span>Ihop {units(sum)} · {percent(gain)} i snitt</span>
    </span>
  );
}

/** The result of some bets in figures. */
export function BetTiles({ data, stage }: { data: Pick<CountBetsResponse, 'summary' | 'counts' | 'staking'>; stage: CountStage | null }) {
  const { settled, won, expectedEv, roi, profit, low, high, closed, beatClose, closeGain, closeSplit, closeTotal } = data.summary;
  return (
    <>
    <section className={`metric-tile-grid metric-tile-grid--${stage === 'last' ? 3 : 4}`} aria-label="Resultat för valda spel">
      <MetricTile label="Vunna spel" value={`${won} av ${settled}`} detail={`${data.counts.pending} väntar på rättning eller avspark`} />
      {stage !== 'last' && <MetricTile label="Slog sista oddset" value={closed ? `${beatClose} av ${closed}` : '—'} detail={closed && closeSplit && closeGain !== null ? <CloseSplit split={closeSplit} sum={closeTotal ?? closeGain * closed} gain={closeGain} /> : closed ? `Vårt odds var ${percent(closeGain)} mot det sista` : 'Visar om oddset sjönk efter att vi spelat'} />}
      <MetricTile label="Vår EV i snitt" value={percent(expectedEv)} detail="Det vi räknade med" tone="brand" />
      <MetricTile
        label="Faktiskt resultat" value={percent(roi)} tone={roi === null ? 'neutral' : roi >= 0 ? 'good' : 'bad'}
        detail={roi === null ? 'Kommer efter första rättningen' : low === null ? `${units(profit)} · för få spel för att dra slutsatser` : `${units(profit)} · troligen mellan ${percent(low)} och ${percent(high)}`}
      />
    </section>
    {data.staking && <StakeResult staking={data.staking} />}
    </>
  );
}

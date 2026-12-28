import { percent, units, type CountBetsResponse, type CountStage } from '../domain/count-bets';
import { MetricTile } from './MetricTile';

/** The result of some bets in figures. */
export function BetTiles({ data, stage }: { data: Pick<CountBetsResponse, 'summary' | 'counts'>; stage: CountStage | null }) {
  const { settled, won, expectedEv, roi, profit, low, high, closed, beatClose, closeGain } = data.summary;
  return (
    <section className={`metric-tile-grid metric-tile-grid--${stage === 'last' ? 3 : 4}`} aria-label="Resultat för valda spel">
      <MetricTile label="Vunna spel" value={`${won} av ${settled}`} detail={`${data.counts.pending} väntar på rättning eller avspark`} />
      {stage !== 'last' && <MetricTile label="Slog sista oddset" value={closed ? `${beatClose} av ${closed}` : '—'} detail={closed ? `Vårt odds var ${percent(closeGain)} mot det sista` : 'Visar om oddset sjönk efter att vi spelat'} />}
      <MetricTile label="Vår EV i snitt" value={percent(expectedEv)} detail="Det vi räknade med" tone="brand" />
      <MetricTile
        label="Faktiskt resultat" value={percent(roi)} tone={roi === null ? 'neutral' : roi >= 0 ? 'good' : 'bad'}
        detail={roi === null ? 'Kommer efter första rättningen' : low === null ? `${units(profit)} · för få spel för att dra slutsatser` : `${units(profit)} · troligen mellan ${percent(low)} och ${percent(high)}`}
      />
    </section>
  );
}

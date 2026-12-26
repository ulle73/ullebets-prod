import { useState } from 'react';
import { Skeleton } from '../../components/Skeleton';
import { StateNotice } from '../../components/StateNotice';
import { useForecasts } from '../../data/queries';
import { formatClv, formatExpectedRoi, formatOdds, formatPeriod, formatProbability, formatScope, formatStat } from '../../domain/formatters';
import type { ForecastPoint } from '../../domain/types';
import type { MatchPeriod } from './view-model';

const time = new Intl.DateTimeFormat('sv-SE', {
  timeZone: 'Europe/Stockholm', hour: '2-digit', minute: '2-digit', second: '2-digit',
});
const date = new Intl.DateTimeFormat('sv-SE', {
  timeZone: 'Europe/Stockholm', day: 'numeric', month: 'short',
});
const outcomes = { win: 'Vinst', loss: 'Förlust', push: 'Återbetalning' };

function marketKey(p: ForecastPoint) {
  return [p.statKey, p.period, p.scope, p.line, p.direction].join('|');
}

function marketName(p: ForecastPoint) {
  const side = p.direction === 'over' ? 'över' : 'under';
  return `${formatStat(p.statKey)} · ${formatScope(p.scope)} · ${side} ${p.line.toLocaleString('sv-SE')}`;
}

export function MatchForecasts({ matchKey, period }: { matchKey: string; period: MatchPeriod }) {
  const query = useForecasts(matchKey);
  if (query.isLoading) return <Skeleton title="Hämtar modellhistorik" />;
  if (query.isError) return <StateNotice state="failed" title="Modellhistoriken kunde inte hämtas" detail="Försök igen om en stund." />;
  return query.data?.points.length ? <ForecastHistory points={query.data.points} period={period} /> : null;
}

export function ForecastHistory({ points, period }: { points: ForecastPoint[]; period: MatchPeriod }) {
  const [selectedModel, setModel] = useState('');
  const [selectedMarket, setMarket] = useState('');
  const available = points.filter(p => p.period === period);
  const models = new Map(points.map(p => [p.modelId, p.modelLabel]));
  const modelOptions = [...models].sort((a, b) => a[1].localeCompare(b[1], 'sv'));
  const model = models.has(selectedModel) ? selectedModel : modelOptions[0]?.[0];
  const forecasts = available.filter(p => p.modelId === model);
  const markets = new Map(forecasts.map(p => [marketKey(p), marketName(p)]));
  const options = [...markets].sort((a, b) => a[1].localeCompare(b[1], 'sv', { numeric: true }));
  const market = markets.has(selectedMarket) ? selectedMarket : options[0]?.[0];
  const series = forecasts.filter(p => marketKey(p) === market);
  const close = series.find(p => p.closingOdds !== null)?.closingOdds;

  return (
    <section id="modeller" className="analytics-panel forecast-history" aria-label="Modellhistorik">
      <header className="analytics-section-title"><h2>Odds och EV</h2><span>{formatPeriod(period)} · Simulering</span></header>
      {models.size > 0 && (
          <div className="forecast-controls">
            <label>Modell
              <select value={model} onChange={event => setModel(event.target.value)}>
                {modelOptions.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
              </select>
            </label>
            <label>Marknad och lina
              <select value={market ?? ''} disabled={!options.length} onChange={event => setMarket(event.target.value)}>
                {!options.length && <option value="">Inga linor för perioden</option>}
                {options.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
              </select>
            </label>
          </div>
      )}
      {!series.length ? <p>Inga giltiga prognoser för vald modell och period.</p> : (
        <>
          <table aria-label="Prognoser före avspark">
            <thead><tr><th>Odds hämtat</th><th>Odds</th><th>Modell P</th><th>EV</th><th>CLV</th><th>Utfall</th></tr></thead>
            <tbody>
              {series.map(p => (
                <tr key={p.checkpoint + p.capturedAt}>
                  <th scope="row">
                    <time dateTime={p.capturedAt}>{date.format(new Date(p.capturedAt))} {time.format(new Date(p.capturedAt))}</time>
                    <small>Prognos {time.format(new Date(p.predictedAt))}</small>
                  </th>
                  <td data-label="Odds">{formatOdds(p.odds)}</td>
                  <td data-label="Modell P">{formatProbability(p.probability)}</td>
                  <td data-label="EV" className={p.ev > 0 ? 'is-positive' : undefined}>{formatExpectedRoi(p.ev)}</td>
                  <td data-label="CLV">{p.clvPct !== null ? formatClv(p.clvPct) : p.checkpoint === 'T_MINUS_10M' ? 'Stängning' : '—'}</td>
                  <td>{p.result ? outcomes[p.result] : 'Väntar'}{p.actual !== null && <small>Antal {p.actual}</small>}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>Svensk tid. EV är modellens förväntade avkastning. {close != null
            ? `CLV jämför med stängningsoddset ${formatOdds(close)} på samma lina.`
            : 'CLV kräver ett senare officiellt stängningsodds på samma lina.'}</p>
        </>
      )}
    </section>
  );
}

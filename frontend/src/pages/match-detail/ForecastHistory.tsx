import { useState } from 'react';
import { Skeleton } from '../../components/Skeleton';
import { StateNotice } from '../../components/StateNotice';
import { useForecasts } from '../../data/queries';
import { formatCheckpoint, formatClv, formatExpectedRoi, formatOdds, formatPeriod, formatProbability, formatScope, formatStat } from '../../domain/formatters';
import type { ForecastPoint } from '../../domain/types';
import type { MatchPeriod } from './view-model';

const time = new Intl.DateTimeFormat('sv-SE', {
  timeZone: 'Europe/Stockholm', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit',
});
const outcomes = { win: 'Vinst', loss: 'Förlust', push: 'Pengarna tillbaka' };

function marketKey(p: ForecastPoint) {
  return [p.statKey, p.period, p.scope, p.line, p.direction].join('|');
}

function marketName(p: ForecastPoint) {
  const side = p.direction === 'over' ? 'över' : 'under';
  return `${formatStat(p.statKey)} · ${formatScope(p.scope)} · ${side} ${p.line.toLocaleString('sv-SE')}`;
}

export function MatchForecasts({ matchKey, period }: { matchKey: string; period: MatchPeriod }) {
  const query = useForecasts(matchKey);
  if (query.isLoading) return <Skeleton title="Hämtar de äldre modellerna" />;
  if (query.isError) return <StateNotice state="failed" title="De äldre modellerna kunde inte hämtas" detail="Försök igen om en stund." />;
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
      <header className="analytics-section-title"><h2>Så räknade de äldre modellerna</h2><span>{formatPeriod(period)}</span></header>
      {models.size > 0 && (
          <div className="forecast-controls">
            <label>Modell
              <select value={model} onChange={event => setModel(event.target.value)}>
                {modelOptions.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
              </select>
            </label>
            <label>Spel
              <select value={market ?? ''} disabled={!options.length} onChange={event => setMarket(event.target.value)}>
                {!options.length && <option value="">Inga spel för perioden</option>}
                {options.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
              </select>
            </label>
          </div>
      )}
      {!series.length ? <p>Modellen har inte räknat på något här. Byt modell eller period.</p> : (
        <>
          <table aria-label="Modellens räkning före avspark">
            <thead><tr><th>När</th><th>Odds</th><th>Chans</th><th>EV</th><th>Mot sista</th><th>Resultat</th></tr></thead>
            <tbody>
              {series.map(p => (
                <tr key={p.checkpoint + p.capturedAt}>
                  <th scope="row">
                    {formatCheckpoint(p.checkpoint)}
                    <small><time dateTime={p.capturedAt}>{time.format(new Date(p.capturedAt))}</time></small>
                  </th>
                  <td data-label="Odds">{formatOdds(p.odds)}</td>
                  <td data-label="Chans">{formatProbability(p.probability)}</td>
                  <td data-label="EV" className={p.ev > 0 ? 'is-positive' : undefined}>{formatExpectedRoi(p.ev)}</td>
                  <td data-label="Mot sista">{p.clvPct !== null ? formatClv(p.clvPct) : p.checkpoint === 'T_MINUS_10M' ? 'Sista' : '—'}</td>
                  <td>{p.result ? outcomes[p.result] : 'Väntar'}{p.actual !== null && <small>Det blev {p.actual}</small>}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>EV är vad modellen trodde att spelet skulle ge i snitt. {close != null
            ? `Mot sista jämför med oddset strax före avspark, ${formatOdds(close)}.`
            : 'Mot sista fylls i när oddset strax före avspark finns.'}</p>
        </>
      )}
    </section>
  );
}

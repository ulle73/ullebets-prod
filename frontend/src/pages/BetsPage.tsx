import { PageTitle } from '../components/PageTitle';
import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { BetGroup, BetOdds, StrengthLabel } from '../components/BetRow';
import { Choice, ChoiceOrList } from '../components/Choice';
import { ClosingCards, ClosingTable } from '../components/ClosingRecord';
import { ModelChoice } from '../components/ModelChoice';
import { useModelChoice } from '../components/useModelChoice';
import { MatchHead } from '../components/MatchHead';
import { MetricTile } from '../components/MetricTile';
import { PlusLines } from '../components/PlusLines';
import { ResultCurve } from '../components/ResultCurve';
import { StateNotice } from '../components/StateNotice';
import { useNewSince } from '../data/last-visit';
import { useCountBets } from '../data/queries';
import {
  before, betTitle, count, dayName, groupBy, matchName, odds, percent, spanNames, spans, stageNames, stages, statNames, units, when,
  type CountBet, type CountBetsResponse, type CountStage, type CountStat, type OddsSpan,
} from '../domain/count-bets';
import { matchDetailPath } from '../domain/match-route';

const PAGE = 50;

function MatchCard({ bets, showDay = false, since = null }: { bets: CountBet[]; showDay?: boolean; since?: number | null }) {
  return (
    <section className="bet-match">
      <MatchHead match={bets[0]!} showDay={showDay} />
      <BetGroup bets={bets} since={since} />
    </section>
  );
}

/** Matches still to come first, by day. Those that have started can no longer be bet on and come last. */
function MatchDays({ bets, since }: { bets: CountBet[]; since: number | null }) {
  const started = bets.filter((bet) => bet.status === 'waiting');
  const days = groupBy(bets.filter((bet) => bet.status !== 'waiting'), (bet) => dayName(bet.startTime));
  return (
    <>
      {days.map(([day, rows]) => (
        <section className="bet-day" key={day}>
          <h2>{day}</h2>
          <div className="bet-grid">{groupBy(rows, (bet) => bet.matchKey).map(([key, group]) => <MatchCard bets={group} since={since} key={key} />)}</div>
        </section>
      ))}
      {started.length > 0 && (
        <section className="bet-day">
          <h2>Har börjat</h2>
          <div className="bet-grid">{groupBy(started, (bet) => bet.matchKey).map(([key, group]) => <MatchCard bets={group} showDay key={key} />)}</div>
        </section>
      )}
    </>
  );
}

function BetTable({ bets }: { bets: CountBet[] }) {
  const early = bets.some((bet) => bet.stage !== 'last');
  return (
    <div className="bet-table bet-table--stack">
      <table>
        <thead><tr><th>Spel</th><th>När</th><th>Odds</th>{early && <th>Sista oddset</th>}<th>Vi trodde</th><th>Det blev</th><th>Vår EV</th><th>Resultat</th></tr></thead>
        <tbody>
          {bets.map((bet) => (
            <tr key={bet.id}>
              <th scope="row"><Link to={matchDetailPath(bet.matchKey)}>{betTitle(bet)}</Link><span>{matchName(bet)} · {when(bet.startTime)}</span></th>
              <td data-label="När">{before(bet.minutesBefore)}</td>
              <td data-label="Odds"><BetOdds bet={bet} /></td>
              {early && <td data-label="Sista oddset" className={bet.closingOdds && bet.odds > bet.closingOdds ? 'is-won' : undefined}>{bet.closingOdds ? odds(bet.closingOdds) : '—'}</td>}
              <td data-label="Vi trodde">{count(bet.expected)}</td><td data-label="Det blev">{bet.actual}</td><td data-label="Vår EV"><span>{percent(bet.ev)} <StrengthLabel bet={bet} /></span></td>
              <td data-label="Resultat" className={bet.status === 'won' ? 'is-won' : 'is-lost'}>{units(bet.profit)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Tiles({ data, stage }: { data: CountBetsResponse; stage: CountStage | null }) {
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

function ClosingView({ data, stat }: { data: CountBetsResponse; stat: CountStat | null }) {
  return (
    <>
      <section className="bet-day">
        <h2>Hur ofta slår CLV-modellen stängningsoddset?</h2>
        <p className="bets-trained">CLV-modellen gissar vilka odds som sjunker före avspark. Vi jämför första oddset med det sista, 5 till 30 minuter före matchen.</p>
        <ClosingCards stats={data.closing.stats} stat={stat} />
        <p className="bets-explain">Att slå stängningsoddset är inte samma sak som vinst. I testet var hörntipsen värda −4,7 % när Unibets marginal räknats bort. För skott klarade modellen inte vårt krav, så den siffran kan vara tur. På de 20 nyaste matcherna i testet, från december 2026, syntes ingen fördel alls. Spelen med positivt väntat värde ligger under Kommande och Rättade.</p>
      </section>
      {data.closing.tips.length > 0 ? <><h2>Tipsen</h2><ClosingTable tips={data.closing.tips} /></>
        : <StateNotice state="empty" title="Inga nya tips än" detail="Ett tips sparas när vi hämtar första oddset till en match." />}
    </>
  );
}

const isStage = (value: string | null): value is CountStage => value !== null && value in stageNames;
const isSpan = (value: string | null): value is OddsSpan => value !== null && value in spanNames;
const isStat = (value: string | null): value is CountStat => value !== null && value in statNames;

export function BetsPage() {
  const [params, setParams] = useSearchParams();
  const [limit, setLimit] = useState(PAGE);
  const [model, setModel] = useModelChoice();
  const rawStat = params.get('typ');
  const stat = isStat(rawStat) ? rawStat : null;
  const rawStage = params.get('tid');
  const stage = isStage(rawStage) ? rawStage : null;
  const view = params.get('visa');
  const settled = view === 'rattade';
  const closing = view === 'stangning';
  const plus = view === 'plus';
  const plusSettled = plus && params.get('klart') === 'ja';
  const rawSpan = params.get('odds');
  const span = isSpan(rawSpan) ? rawSpan : null;
  const bets = useCountBets({ stat, stage, model, status: settled ? 'settled' : 'pending', limit });
  const change = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setLimit(PAGE);
    setParams(next, { replace: true });
  };
  const data = bets.data;
  const since = useNewSince(settled || closing || plus ? undefined : data?.generatedAt);
  // The four newest matches in full, everything in the table.
  const latest = data ? groupBy(data.bets, (bet) => bet.matchKey).slice(0, 4) : [];
  const total = (name: CountStage) => data?.cells.filter((c) => c.stage === name && (!stat || c.stat === stat)).reduce((sum, c) => sum + c.bets, 0) ?? 0;
  // No prices are fetched 12 hours before kickoff today, so that choice only shows up if there are bets.

  return (
    <div className="page-stack bets-page">
      <header className="bets-header">
        <PageTitle name="Spel" /><h1>Spel</h1>
        <p>Modellen spelar 1 enhet på papper varje gång vi hämtar odds och den tycker att oddset är för högt. Inga riktiga pengar.</p>
      </header>
      <div className="bet-filters">
        {!closing && !plus && <ModelChoice value={model} onChange={(value) => { setLimit(PAGE); setModel(value); }} />}
        <Choice label="Vad som visas" value={settled ? 'rattade' : closing ? 'stangning' : plus ? 'plus' : ''} onChange={(v) => change('visa', v)}
          options={[['', `Kommande${data ? ` (${data.counts.pending})` : ''}`], ['rattade', `Rättade${data ? ` (${data.counts.settled})` : ''}`], ['plus', 'Alla plus\u2011spel'], ['stangning', 'Mot stängningsoddset']]} />
        {plus && <Choice label="Kommande eller rättade plus-spel" value={plusSettled ? 'ja' : ''} onChange={(v) => change('klart', v)} options={[['', 'Ej spelade'], ['ja', 'Rättade']]} />}
        {plus && <ChoiceOrList<OddsSpan | ''> label="Odds" value={span ?? ''} onChange={(v) => change('odds', v)} options={[['', 'Alla odds'], ...spans.map((name): [OddsSpan, string] => [name, spanNames[name]])]} />}
        {!closing && <ChoiceOrList<CountStage | ''> label="När vi spelade" value={stage ?? ''} onChange={(v) => change('tid', v)}
          options={[['', 'Alla tider'], ...stages.filter((name) => name !== '12h' || total(name) > 0).map((name): [CountStage, string] => [name, plus ? stageNames[name] : `${stageNames[name]} (${total(name)})`])]} />}
        <ChoiceOrList label="Typ av spel" value={stat ?? ''} onChange={(v) => change('typ', v)}
          options={[['', 'Alla'], ['totalShots', statNames.totalShots], ['shotsOnGoal', statNames.shotsOnGoal], ...(plus ? [] : [['cornerKicks', statNames.cornerKicks] as [CountStat, string]])]} />
      </div>
      {plus ? <PlusLines stat={stat === 'cornerKicks' ? null : stat} stage={stage} span={span} settled={plusSettled} /> : bets.isLoading ? <StateNotice state="loading" title="Hämtar spelen" detail="Det tar bara ett ögonblick." />
        : bets.isError || !data ? <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." />
          : closing ? <ClosingView data={data} stat={stat} /> : (
            <>
              {settled && <Tiles data={data} stage={stage} />}
              {settled && !stage && data.bets.length > 0 && <p className="bets-trained">Här räknas samma match flera gånger, en gång per tid vi spelade. Välj en tid för att jämföra.</p>}
              {!data.bets.length ? (
                <StateNotice state="empty" title={settled ? 'Inga rättade spel än' : 'Inga kommande spel just nu'}
                  detail={settled ? 'Spelen rättas några timmar efter matchen.'
                    : model === 'average_218' ? 'Modell 218 spelar sällan. Den tar bara över på skott och skott på mål, till odds mellan 1,50 och 4. Spelen från Dagens modell finns kvar, välj den här ovanför.'
                      : 'Ett spel dyker upp här när vi har hämtat nya odds och modellen tycker att något är för högt.'} />
              ) : settled ? (
                <>
                  {data.curve.length >= 5 && <ResultCurve points={data.curve} />}
                  <section className="bet-day">
                    <h2>Senast rättade</h2>
                    <div className="bet-grid">{latest.map(([key, group]) => <MatchCard bets={group} showDay key={key} />)}</div>
                  </section>
                  <h2>Alla rättade spel</h2>
                  <BetTable bets={data.bets} />
                </>
              ) : <MatchDays bets={data.bets} since={since} />}
              {data.hasMore && limit < 200 && <button type="button" className="bet-more" onClick={() => setLimit(200)}>Visa fler</button>}
            </>
          )}
    </div>
  );
}

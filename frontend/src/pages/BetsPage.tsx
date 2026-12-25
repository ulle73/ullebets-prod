import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { BetRow } from '../components/BetRow';
import { Choice } from '../components/Choice';
import { MetricTile } from '../components/MetricTile';
import { ResultCurve } from '../components/ResultCurve';
import { StateNotice } from '../components/StateNotice';
import { TeamCrest } from '../components/TeamCrest';
import { useCountBets } from '../data/queries';
import {
  betTitle, count, dayName, groupBy, matchName, odds, percent, stageNames, statNames, units, when,
  type CountBet, type CountBetsResponse, type CountStage, type CountStat,
} from '../domain/count-bets';
import { formatKickoff } from '../domain/formatters';
import { matchDetailPath } from '../domain/match-route';

const PAGE = 50;

function MatchCard({ bets, showDay = false }: { bets: CountBet[]; showDay?: boolean }) {
  const match = bets[0]!;
  return (
    <section className="bet-match">
      <Link className="bet-match__head" to={matchDetailPath(match.matchKey)}>
        <span className="bet-match__crests"><TeamCrest name={match.homeTeamName} teamKey={match.homeTeamKey} /><TeamCrest name={match.awayTeamName} teamKey={match.awayTeamKey} /></span>
        <span className="bet-match__name"><strong>{matchName(match)}</strong><span>{match.leagueName}</span></span>
        <time dateTime={match.startTime}>{showDay ? when(match.startTime) : formatKickoff(match.startTime)}</time>
      </Link>
      {bets.map((bet) => <BetRow bet={bet} key={bet.id} />)}
    </section>
  );
}

function MatchDays({ bets }: { bets: CountBet[] }) {
  return groupBy(bets, (bet) => dayName(bet.startTime)).map(([day, rows]) => (
    <section className="bet-day" key={day}>
      <h2>{day}</h2>
      <div className="bet-grid">{groupBy(rows, (bet) => bet.matchKey).map(([key, group]) => <MatchCard bets={group} key={key} />)}</div>
    </section>
  ));
}

function BetTable({ bets }: { bets: CountBet[] }) {
  const first = bets.some((bet) => bet.stage === 'first');
  return (
    <div className="bet-table bet-table--stack">
      <table>
        <thead><tr><th>Spel</th><th>Odds</th>{first && <th>Sista oddset</th>}<th>Vi trodde</th><th>Det blev</th><th>Vår EV</th><th>Resultat</th></tr></thead>
        <tbody>
          {bets.map((bet) => (
            <tr key={bet.id}>
              <th scope="row"><Link to={matchDetailPath(bet.matchKey)}>{betTitle(bet)}</Link><span>{matchName(bet)} · {when(bet.startTime)}</span></th>
              <td data-label="Odds">{odds(bet.odds)}</td>
              {first && <td data-label="Sista oddset" className={bet.closingOdds && bet.odds > bet.closingOdds ? 'is-won' : undefined}>{bet.closingOdds ? odds(bet.closingOdds) : '—'}</td>}
              <td data-label="Vi trodde">{count(bet.expected)}</td><td data-label="Det blev">{bet.actual}</td><td data-label="Vår EV">{percent(bet.ev)}</td>
              <td data-label="Resultat" className={bet.status === 'won' ? 'is-won' : 'is-lost'}>{units(bet.profit)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Tiles({ data, stage }: { data: CountBetsResponse; stage: CountStage }) {
  const { settled, won, expectedEv, roi, profit, low, high, closed, beatClose, closeGain } = data.summary;
  return (
    <section className={`metric-tile-grid metric-tile-grid--${stage === 'first' ? 4 : 3}`} aria-label="Resultat för valda spel">
      <MetricTile label="Vunna spel" value={`${won} av ${settled}`} detail={`${data.counts.pending} väntar på rättning eller avspark`} />
      {stage === 'first' && <MetricTile label="Slog sista oddset" value={closed ? `${beatClose} av ${closed}` : '—'} detail={closed ? `Vårt odds var ${percent(closeGain)} mot det sista` : 'Visar om oddset sjönk efter att vi spelat'} />}
      <MetricTile label="Vår EV i snitt" value={percent(expectedEv)} detail="Det vi räknade med" tone="brand" />
      <MetricTile
        label="Faktiskt resultat" value={percent(roi)} tone={roi === null ? 'neutral' : roi >= 0 ? 'good' : 'bad'}
        detail={roi === null ? 'Kommer efter första rättningen' : low === null ? `${units(profit)} · för få spel för att dra slutsatser` : `${units(profit)} · troligen mellan ${percent(low)} och ${percent(high)}`}
      />
    </section>
  );
}

const isStat = (value: string | null): value is CountStat => value !== null && value in statNames;

export function BetsPage() {
  const [params, setParams] = useSearchParams();
  const [limit, setLimit] = useState(PAGE);
  const rawStat = params.get('typ');
  const stat = isStat(rawStat) ? rawStat : null;
  const stage: CountStage = params.get('odds') === 'sista' ? 'last' : 'first';
  const settled = params.get('visa') === 'rattade';
  const bets = useCountBets({ stat, stage, status: settled ? 'settled' : 'pending', limit });
  const change = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setLimit(PAGE);
    setParams(next, { replace: true });
  };
  const data = bets.data;
  // The four newest matches in full, everything in the table.
  const latest = data ? groupBy(data.bets, (bet) => bet.matchKey).slice(0, 4) : [];
  const total = (name: CountStage) => (data ? ` (${data.cells.filter((c) => c.stage === name && (!stat || c.stat === stat)).reduce((sum, c) => sum + c.bets, 0)})` : '');

  return (
    <div className="page-stack bets-page">
      <header className="bets-header">
        <h1>Spel</h1>
        <p>Modellen spelar 1 enhet på papper när den tycker att oddset är för högt. Inga riktiga pengar.</p>
      </header>
      <div className="bet-filters">
        <Choice label="Kommande eller rättade" value={settled ? 'rattade' : ''} onChange={(v) => change('visa', v)}
          options={[['', `Kommande${data ? ` (${data.counts.pending})` : ''}`], ['rattade', `Rättade${data ? ` (${data.counts.settled})` : ''}`]]} />
        <Choice label="Vilket odds" value={stage === 'last' ? 'sista' : ''} onChange={(v) => change('odds', v)}
          options={[['', stageNames.first + total('first')], ['sista', stageNames.last + total('last')]]} />
        <Choice label="Typ av spel" value={stat ?? ''} onChange={(v) => change('typ', v)}
          options={[['', 'Alla'], ['totalShots', statNames.totalShots], ['shotsOnGoal', statNames.shotsOnGoal], ['cornerKicks', statNames.cornerKicks]]} />
      </div>
      {bets.isLoading ? <StateNotice state="loading" title="Hämtar spelen" detail="Det tar bara ett ögonblick." />
        : bets.isError || !data ? <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." />
          : (
            <>
              {settled && <Tiles data={data} stage={stage} />}
              {!data.bets.length ? (
                <StateNotice state="empty" title={settled ? 'Inga rättade spel än' : 'Inga kommande spel just nu'}
                  detail={settled ? 'Spelen rättas några timmar efter matchen.'
                    : stage === 'first' ? 'Ett spel dyker upp här när Unibet släpper sina första odds och modellen tycker att de är för höga.'
                      : 'Ett spel dyker upp här 30 till 5 minuter före avspark, om modellen tycker att oddset är för högt.'} />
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
              ) : <MatchDays bets={data.bets} />}
              {data.hasMore && limit < 200 && <button type="button" className="bet-more" onClick={() => setLimit(200)}>Visa fler</button>}
            </>
          )}
    </div>
  );
}

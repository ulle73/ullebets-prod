import { PageTitle } from '../components/PageTitle';
import { Activity, BarChart3, CalendarDays, ChevronDown, Crosshair, SlidersHorizontal, Target } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { SignalCard } from '../components/SignalCard';
import { StateNotice } from '../components/StateNotice';
import { VerdictIcon } from '../components/VerdictIcon';
import { useDashboard, useMatchupEvaluation } from '../data/queries';
import { groupBy } from '../domain/count-bets';
import type { MatchupEntry } from '../domain/types';

function formatPct(value: number | null): string {
  return value === null ? 'Saknas' : `${value.toLocaleString('sv-SE', { maximumFractionDigits: 1 })} %`;
}

function formatSigned(value: number | null, suffix = ''): string {
  return value === null ? 'Saknas' : `${value.toLocaleString('sv-SE', { minimumFractionDigits: 1, maximumFractionDigits: 1, signDisplay: 'always' })}${suffix}`;
}

function resolvedLabel(count: number): string {
  return `${count} ${count === 1 ? 'rättad' : 'rättade'}`;
}

/** The strongest card of each match, with the match's other cards folded away: one match can hold half the list. */
function SignalList({ rows }: { rows: MatchupEntry[] }) {
  return (
    <div className="signal-list">
      {groupBy(rows, (row) => row.matchKey ?? row.entryKey).map(([key, [first, ...rest]]) => first && (
        <div className="signal-match" key={key}>
          <SignalCard signal={first} rankTotal={rows.length} />
          {rest.length > 0 && (
            <details>
              <summary>{rest.length} till i {first.homeTeamName ?? 'okänt lag'} – {first.awayTeamName ?? 'okänt lag'}<ChevronDown size={15} aria-hidden="true" /></summary>
              <div className="signal-list">{rest.map((row) => <SignalCard key={row.entryKey} signal={row} rankTotal={rows.length} />)}</div>
            </details>
          )}
        </div>
      ))}
    </div>
  );
}

const dayAfter = (day: string) => new Date(Date.parse(`${day}T12:00:00Z`) + 86_400_000).toISOString().slice(0, 10);

export function OverviewPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedDate = searchParams.get('date') || undefined;
  const dashboard = useDashboard(requestedDate);
  const evaluation = useMatchupEvaluation(
    requestedDate ? { dateFrom: requestedDate, dateTo: requestedDate } : {},
    Boolean(requestedDate),
  );
  const [league, setLeague] = useState('all');
  const [stat, setStat] = useState('all');

  const matchups = useMemo(() => dashboard.data?.matchups ?? [], [dashboard.data?.matchups]);
  const leagues = useMemo(() => Array.from(new Set(matchups.map((row) => row.leagueName).filter((value): value is string => Boolean(value)))).sort(), [matchups]);
  const stats = useMemo(() => Array.from(new Map(matchups.filter((row) => row.statKey).map((row) => [row.statKey!, row.statLabel ?? row.statKey!])).entries()).sort((a, b) => a[1].localeCompare(b[1], 'sv')), [matchups]);
  const filtered = matchups.filter((row) => (league === 'all' || row.leagueName === league) && (stat === 'all' || row.statKey === stat));
  const over = filtered.filter((row) => row.condition === 'OVER');
  const under = filtered.filter((row) => row.condition === 'UNDER');

  if (dashboard.isLoading) {
    return <StateNotice state="loading" title="Hämtar dagens matcher" detail="Matchlistan och matchup-rankingen uppdateras." />;
  }
  if (dashboard.isError) {
    return <StateNotice state="failed" title="Dagens matcher kunde inte hämtas" detail="Försök igen om en stund. Ingen reservdata visas när källan inte kan nås." />;
  }
  if (!dashboard.data) {
    return <StateNotice state="empty" title="Ingen matchdata tillgänglig" detail="Det finns ingen läsbar data för den aktuella vyn." />;
  }

  const data = dashboard.data;
  const sourceLabel = data.matchupSource === 'computed_read_only'
    ? 'Aktuell matchup-ranking'
    : data.matchupSource === 'persisted'
      ? 'Matchup-ranking'
      : 'Ranking saknas';

  return (
    <div className="page-stack">
      <section className="page-hero">
        <div>
          <p className="eyebrow">Översikt</p>
          <PageTitle name="Dagens matchups" /><h1>Dagens matchups</h1>
          <p className="page-subtitle">Där lagens statistik pekar tydligast mot över eller under. Poängen är en rangordning, inte en chans.</p>
        </div>
        <div className="summary-strip" aria-label="Översiktsstatus">
          <span><CalendarDays size={14} />{data.selectedDate}</span>
          <span><Activity size={14} />{data.matches.length} matcher</span>
          <span>{sourceLabel}</span>
        </div>
      </section>

      {data.matches.length === 0 ? (
        <StateNotice state="empty" title="Inga matcher för valt datum" detail="Välj ett annat datum för att se tillgängliga matcher." />
      ) : null}
      {data.matches.length > 0 && matchups.length === 0 ? (
        <>
          <StateNotice state="empty" title="Ingen rangordning för den här dagen" detail="Den räknas fram för matcher som inte har börjat." />
          <button type="button" className="bet-more" onClick={() => setSearchParams((current) => { const next = new URLSearchParams(current); next.set('date', dayAfter(data.selectedDate)); return next; })}>Visa nästa dag</button>
        </>
      ) : null}

      {evaluation.data && evaluation.data.predictor.resolved + evaluation.data.market.resolved > 0 ? (
        <div className="matchup-results-overview">
          <div className="matchup-summary-panels">
            <section className="matchup-summary-panel" aria-label="Hade vi rätt?">
              <header><span className="matchup-summary-panel__icon"><Target size={17} aria-hidden="true" /></span><div><h2>Hade vi rätt?</h2><p>Blev det fler eller färre än ligans snitt, som vi trodde</p></div></header>
              <div className="matchup-summary-panel__metrics">
                <article><span>Rättade</span><strong>{evaluation.data.predictor.resolved}</strong><small>av {evaluation.data.predictor.contexts}</small></article>
                <article><span>Träffsäkerhet</span><strong>{formatPct(evaluation.data.predictor.nonPushHitRatePct)}</strong><small className="matchup-verdict-counts"><span><VerdictIcon label="Antal predictorträffar" tone="success" />{evaluation.data.predictor.hits}</span><span><VerdictIcon label="Antal predictormissar" tone="failure" />{evaluation.data.predictor.misses}</span>{evaluation.data.predictor.pushes ? <span><VerdictIcon label="Antal predictorpushar" tone="push" />{evaluation.data.predictor.pushes}</span> : null}</small></article>
                <article><span>Så långt från snittet</span><strong>{formatSigned(evaluation.data.predictor.medianSignedResidual)}</strong><small>åt vårt håll, i mitten av alla</small></article>
                <article><span>Bättre än att alltid gissa lika</span><strong>{formatSigned(evaluation.data.predictor.constantDirectionBaseline.liftPctPoints, ' punkter')}</strong><small>{evaluation.data.predictor.constantDirectionBaseline.bestDirection === 'tie' ? 'Över och under är lika vanliga' : evaluation.data.predictor.constantDirectionBaseline.bestDirection ? `Jämfört med alltid ${evaluation.data.predictor.constantDirectionBaseline.bestDirection === 'over' ? 'över' : 'under'}` : 'För få matcher'}</small></article>
              </div>
            </section>

            <section className="matchup-summary-panel" aria-label="Om man hade spelat">
              <header><span className="matchup-summary-panel__icon"><Crosshair size={17} aria-hidden="true" /></span><div><h2>Om man hade spelat</h2><p>Där Unibet hade samma spel</p></div></header>
              <div className="matchup-summary-panel__metrics">
                <article><span>Spel som fanns</span><strong>{evaluation.data.market.eligible}</strong><small>{evaluation.data.coverage.marketEligiblePct === null ? 'Andel saknas' : `${formatPct(evaluation.data.coverage.marketEligiblePct)} av alla`}</small></article>
                <article><span>Rättade</span><strong>{evaluation.data.market.resolved}</strong><small>räknas i resultatet</small></article>
                <article><span>Resultat</span><strong>{formatPct(evaluation.data.market.roiPct)}</strong><small>{evaluation.data.market.resolved ? `${evaluation.data.market.pnlUnits.toLocaleString('sv-SE', { maximumFractionDigits: 2, signDisplay: 'always' })} u` : 'Inget avgjort än'}</small></article>
                <article><span>Mot sista oddset</span><strong>{formatPct(evaluation.data.market.meanClvPct)}</strong><small>Sista odds finns för {evaluation.data.market.closingCovered} av {evaluation.data.market.resolved}</small><small>Slog det {evaluation.data.market.beatClosing} av {evaluation.data.market.closingCovered}</small></article>
              </div>
            </section>
          </div>

          <details className="matchup-diagnostics">
            <summary><span><BarChart3 size={15} aria-hidden="true" />Hur ofta höga poäng har rätt</span><ChevronDown size={15} aria-hidden="true" /></summary>
            <div className="matchup-diagnostics__content">
              <p>Poängen är en rangordning, inte en chans. Här står hur ofta varje poängnivå hade rätt.</p>
              <div className="matchup-score-buckets">
                {evaluation.data.predictor.scoreBuckets.map((bucket) => (
                  <article key={bucket.key}>
                    <span>{bucket.label}</span>
                    <strong>{formatPct(bucket.nonPushHitRatePct)}</strong>
                    <small>{resolvedLabel(bucket.resolved)}</small>
                    <small>Från snittet {formatSigned(bucket.medianSignedResidual)}</small>
                  </article>
                ))}
              </div>
            </div>
          </details>
        </div>
      ) : null}

      {matchups.length > 0 && <><details className="matchup-filter-panel">
        <summary><span><SlidersHorizontal size={15} aria-hidden="true" />Filter</span><ChevronDown size={15} aria-hidden="true" /></summary>
        <div className="filter-toolbar">
          <select aria-label="Liga" value={league} onChange={(event) => setLeague(event.target.value)}>
            <option value="all">Alla ligor</option>
            {leagues.map((value) => <option value={value} key={value}>{value}</option>)}
          </select>
          <select aria-label="Stat" value={stat} onChange={(event) => setStat(event.target.value)}>
            <option value="all">All statistik</option>
            {stats.map(([key, label]) => <option value={key} key={key}>{label}</option>)}
          </select>
        </div>
      </details>

      <div className="signal-columns">
        <section className="signal-column">
          <header className="signal-column__header"><span className="signal-column__dot signal-column__dot--over" /><h2>Fler än snittet</h2><span>{over.length}</span></header>
          <SignalList rows={over} />
        </section>
        <section className="signal-column">
          <header className="signal-column__header"><span className="signal-column__dot signal-column__dot--under" /><h2>Färre än snittet</h2><span>{under.length}</span></header>
          <SignalList rows={under} />
        </section>
      </div></>}
    </div>
  );
}

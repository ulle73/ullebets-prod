import { useSearchParams } from 'react-router-dom';
import { MetricTile } from '../components/MetricTile';
import { OldBetList } from '../components/OldBetList';
import { PageHeader } from '../components/PageHeader';
import { PaginationBar } from '../components/PaginationBar';
import { StateNotice } from '../components/StateNotice';
import { WorkflowFilters, type WorkflowFilter } from '../components/WorkflowFilters';
import { useResults } from '../data/queries';
import { DEFAULT_PAGE_LIMIT, patchSearchParams, resultsQueryFromSearch } from '../data/workflow-query';
import { when } from '../domain/count-bets';
import { formatOdds } from '../domain/formatters';
import { DIRECTION_OPTIONS, PERIOD_OPTIONS, RESULT_STATUS_OPTIONS, SCOPE_OPTIONS, STAT_OPTIONS } from '../domain/workflow-filter-options';

function signed(value: number | null | undefined, unit: string, digits: number): string {
  if (value === null || value === undefined) return '—';
  return `${value > 0 ? '+' : ''}${value.toLocaleString('sv-SE', { minimumFractionDigits: digits, maximumFractionDigits: digits }).replace('-', '−')}${unit}`;
}

export function HistoryPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const readQuery = resultsQueryFromSearch(searchParams);
  const query = useResults(readQuery);
  const limit = readQuery.limit ?? DEFAULT_PAGE_LIMIT;
  const offset = readQuery.offset ?? 0;

  if (query.isLoading) return <StateNotice state="loading" title="Läser historik" detail="Hämtar sparade spel." />;
  if (query.isError || !query.data) return <StateNotice state="failed" title="Historik kunde inte läsas" detail="Försök igen om en stund." />;

  const { summary, rows, page } = query.data;
  const filters: WorkflowFilter[] = [
    { key: 'status', label: 'Status', value: readQuery.status ?? '', options: RESULT_STATUS_OPTIONS },
    { key: 'stat', label: 'Statistik', value: readQuery.stat ?? '', options: STAT_OPTIONS },
    { key: 'period', label: 'Period', value: readQuery.period ?? '', options: PERIOD_OPTIONS },
    { key: 'scope', label: 'Lag', value: readQuery.scope ?? '', options: SCOPE_OPTIONS },
    { key: 'direction', label: 'Riktning', value: readQuery.direction ?? '', options: DIRECTION_OPTIONS },
  ];

  const changeFilter = (key: string, value: string) => setSearchParams(patchSearchParams(searchParams, { [key]: value }, { resetOffset: true }));
  const changeLimit = (value: number) => setSearchParams(patchSearchParams(searchParams, { limit: value }, { resetOffset: true }));
  const changePage = (value: number) => setSearchParams(patchSearchParams(searchParams, { offset: value }));

  return (
    <div className="page-stack">
      <PageHeader eyebrow="Äldre modeller" title="Historik" subtitle="Alla sparade spel från de äldre modellerna och hur de gick. Gamla resultat är inget löfte om framtida vinst." />
      <div className="metric-tile-grid metric-tile-grid--4 old-totals">
        <MetricTile label="Avgjorda spel" value={summary.settled} detail={`av ${summary.rows} sparade`} />
        <MetricTile label="Vunna" value={summary.wins} detail={`${summary.losses} förlorade`} />
        <MetricTile label="Resultat" value={signed(summary.roiPct, ' %', 1)} detail={`${signed(summary.pnlUnits, ' enheter', 0)} totalt`} tone={(summary.roiPct ?? 0) < 0 ? 'bad' : 'good'} />
        <MetricTile label="Slog sista oddset" value={summary.officialClvObservations ? `${summary.beatClosingLine} av ${summary.officialClvObservations}` : '—'} detail="Spel där vi har oddset strax före start" />
      </div>
      {summary.excluded > 0 && <p className="habit-note">{summary.excluded} spel räknas inte, för att uppgifterna inte gick att lita på.</p>}
      <WorkflowFilters filters={filters} pageLimit={limit} onFilterChange={changeFilter} onPageLimitChange={changeLimit} />
      <section className="product-section">
        <div className="section-heading"><div><h2>Alla spel</h2></div></div>
        {rows.length === 0 ? <StateNotice state="empty" title="Ingen historik ännu" detail="Spelen visas här när de har sparats." /> : <OldBetList rows={rows} label="Historikrader" when={when} numbers={(bet) => [{ label: 'Odds', value: 'savedOdds' in bet ? formatOdds(bet.savedOdds) : '—' }]} />}
      </section>
      <PaginationBar offset={offset} limit={limit} total={summary.rows} hasMore={page.hasMore} onPageChange={changePage} />
    </div>
  );
}

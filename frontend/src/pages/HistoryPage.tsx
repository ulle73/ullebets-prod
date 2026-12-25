import { Archive, ShieldAlert } from 'lucide-react';
import { useSearchParams } from 'react-router-dom';
import { ForwardResultTable } from '../components/ForwardResultTable';
import { MetricTile } from '../components/MetricTile';
import { PageHeader } from '../components/PageHeader';
import { PaginationBar } from '../components/PaginationBar';
import { StateNotice } from '../components/StateNotice';
import { WorkflowFilters, type WorkflowFilter } from '../components/WorkflowFilters';
import { useResults } from '../data/queries';
import { DEFAULT_PAGE_LIMIT, patchSearchParams, resultsQueryFromSearch } from '../data/workflow-query';
import { DIRECTION_OPTIONS, PERIOD_OPTIONS, RESULT_STATUS_OPTIONS, SCOPE_OPTIONS, STAT_OPTIONS } from '../domain/workflow-filter-options';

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
      <div className="metric-tile-grid metric-tile-grid--3">
        <MetricTile label="Spel" value={summary.rows} detail="Sparade totalt" icon={<Archive size={14} />} />
        <MetricTile label="Avgjorda" value={summary.settled} detail={`${summary.wins} vinster · ${summary.losses} förluster`} />
        <MetricTile label="Räknas inte" value={summary.excluded} detail="Utanför resultatet" tone="warn" icon={<ShieldAlert size={14} />} />
      </div>
      <WorkflowFilters filters={filters} pageLimit={limit} onFilterChange={changeFilter} onPageLimitChange={changeLimit} />
      <section className="product-section">
        <div className="section-heading"><div><h2>Alla spel</h2></div></div>
        {rows.length === 0 ? <StateNotice state="empty" title="Ingen historik ännu" detail="Spelen visas här när de har sparats." /> : <ForwardResultTable rows={rows} ariaLabel="Historikrader" />}
      </section>
      <PaginationBar offset={offset} limit={limit} total={summary.rows} hasMore={page.hasMore} onPageChange={changePage} />
    </div>
  );
}

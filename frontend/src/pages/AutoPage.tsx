import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Choice } from '../components/Choice';
import { MetricTile } from '../components/MetricTile';
import { OldBetList, oldBetName, outcomeOf } from '../components/OldBetList';
import { OddsMovement } from '../components/OddsMovement';
import { PageHeader } from '../components/PageHeader';
import { PriceSensitivity } from '../components/PriceSensitivity';
import { StateNotice } from '../components/StateNotice';
import { WorkflowFilters, type WorkflowFilter } from '../components/WorkflowFilters';
import { useAuto } from '../data/queries';
import { autoQueryFromSearch, patchSearchParams } from '../data/workflow-query';
import { formatCheckpoint, formatExpectedRoi, formatProbability } from '../domain/formatters';
import type { AutoSelection } from '../domain/types';
import { CHECKPOINT_OPTIONS, DIRECTION_OPTIONS, PERIOD_OPTIONS, SCOPE_OPTIONS, STAT_OPTIONS } from '../domain/workflow-filter-options';

type FamilyFilter = 'v6' | 'legacy' | 'all';
const STATUS_OPTIONS = [['', 'Alla spel'], ['open', 'Väntar'], ['settled', 'Avgjorda'], ['win', 'Vunna'], ['loss', 'Förlorade'], ['push', 'Pengarna tillbaka'], ['excluded', 'Räknas inte']].map(([value, label]) => ({ value: value!, label: label! }));
type ResultFilter = 'all' | 'open' | 'settled' | 'win' | 'loss' | 'push' | 'excluded';

function selectionFamily(row: AutoSelection): Exclude<FamilyFilter, 'all'> {
  if (row.selectionFamily === 'v6') return 'v6';
  const provenance = `${row.modelId ?? ''} ${row.policyId ?? ''}`.toLowerCase();
  return provenance.includes('v6') ? 'v6' : 'legacy';
}

function dateKey(iso: string | null): string {
  if (!iso) return 'missing-date';
  return new Intl.DateTimeFormat('sv-SE', {
    timeZone: 'Europe/Stockholm',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date(iso));
}

function dateHeading(iso: string | null): string {
  if (!iso) return 'Datum saknas';
  return new Intl.DateTimeFormat('sv-SE', {
    timeZone: 'Europe/Stockholm',
    weekday: 'long',
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  }).format(new Date(iso)).replace(/^./, (letter) => letter.toLocaleUpperCase('sv-SE'));
}

function formatTime(iso: string | null): string {
  if (!iso) return '—';
  return new Intl.DateTimeFormat('sv-SE', {
    timeZone: 'Europe/Stockholm',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(iso));
}

function formatPnl(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—';
  const formatted = Math.abs(value).toLocaleString('sv-SE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return `${value > 0 ? '+' : value < 0 ? '−' : ''}${formatted} u`;
}

function observationCount(row: AutoSelection): number {
  return row.observationCount ?? 1;
}

function statusFilterFromQuery(value: string | undefined): ResultFilter {
  return ['open', 'settled', 'win', 'loss', 'push', 'excluded'].includes(value ?? '') ? value as ResultFilter : 'all';
}

function matchesResultFilter(row: AutoSelection, filter: ResultFilter): boolean {
  if (filter === 'all') return true;
  const bucket = outcomeOf(row);
  if (filter === 'settled') return ['win', 'loss', 'push'].includes(bucket);
  return bucket === filter;
}

function formatClv(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—';
  const formatted = Math.abs(value).toLocaleString('sv-SE', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  return `${value > 0 ? '+' : value < 0 ? '−' : ''}${formatted} %`;
}

function acceptedClv(row: AutoSelection): boolean {
  return row.acceptedClv ?? row.officialClv ?? (row.acceptedClvCount ?? 0) > 0;
}

export function AutoPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [familyFilter, setFamilyFilter] = useState<FamilyFilter>('v6');
  const [leagueFilter, setLeagueFilter] = useState('all');
  const serverQuery = autoQueryFromSearch(searchParams);
  const statusFilter = statusFilterFromQuery(serverQuery.status);
  const pageLimit = serverQuery.limit ?? 50;
  const pageOffset = serverQuery.offset ?? 0;
  const query = useAuto(serverQuery);
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar spel och resultat" detail="Det tar några sekunder." />;
  if (query.isError || !query.data) return <StateNotice state="failed" title="Spel & resultat kunde inte läsas" detail="Försök igen om en stund." />;

  const pageV6Count = query.data.selections.filter((row) => selectionFamily(row) === 'v6').length;
  const pageLegacyCount = query.data.selections.length - pageV6Count;
  const v6Count = query.data.summary.byFamily?.v6?.groups ?? pageV6Count;
  const legacyCount = query.data.summary.byFamily?.legacy?.groups ?? pageLegacyCount;
  const allCount = query.data.summary.groups ?? query.data.selections.length;
  const familyRows = query.data.selections.filter((row) => familyFilter === 'all' || selectionFamily(row) === familyFilter);
  const familySummary = familyFilter === 'all'
    ? query.data.summary
    : query.data.summary.byFamily?.[familyFilter];
  const leagues = [...new Set(familyRows.map((row) => row.leagueName).filter((value): value is string => Boolean(value)))].sort((a, b) => a.localeCompare(b, 'sv-SE'));
  const visibleRows = familyRows.filter((row) => {
    if (!matchesResultFilter(row, statusFilter)) return false;
    return leagueFilter === 'all' || row.leagueName === leagueFilter;
  });
  const settledRows = familyRows.filter((row) => ['win', 'loss', 'push'].includes(outcomeOf(row)));
  const openRows = familyRows.filter((row) => outcomeOf(row) === 'open');
  const localTotalPnl = settledRows.reduce((sum, row) => sum + (row.pnlUnits ?? 0), 0);
  const localTotalStake = settledRows.reduce((sum, row) => sum + (row.stakeUnits ?? 1), 0);
  const totalPnl = familySummary?.pnlUnits ?? localTotalPnl;
  const roi = familySummary?.roiPct !== null && familySummary?.roiPct !== undefined
    ? familySummary.roiPct / 100
    : localTotalStake > 0 ? localTotalPnl / localTotalStake : null;
  const openObservationCount = familySummary?.open ?? openRows.reduce((sum, row) => sum + observationCount(row), 0);
  const settledObservationCount = familySummary?.settled ?? settledRows.reduce((sum, row) => sum + observationCount(row), 0);
  const wonObservationCount = familySummary?.wins ?? settledRows.filter((row) => outcomeOf(row) === 'win').reduce((sum, row) => sum + observationCount(row), 0);
  const lostObservationCount = familySummary?.losses ?? settledRows.filter((row) => outcomeOf(row) === 'loss').reduce((sum, row) => sum + observationCount(row), 0);
  const separatedRows = (query.data.excludedComboLegCount ?? 0) + (query.data.excludedShadowPredictionCount ?? 0);
  const acceptedRows = familyRows.filter(acceptedClv);
  const acceptedClvCount = familySummary?.acceptedClvCount
    ?? acceptedRows.reduce((sum, row) => sum + (row.acceptedClvCount ?? 1), 0);
  const beatClosingLineCount = familySummary?.beatClosingLineCount
    ?? acceptedRows.reduce((sum, row) => sum + (row.beatClosingLineCount ?? (row.beatClosingLine ? 1 : 0)), 0);
  const averageAcceptedClvPct = familySummary?.averageAcceptedClvPct
    ?? (acceptedRows.length > 0
      ? acceptedRows.reduce((sum, row) => sum + (row.averageClvPct ?? row.clvPct ?? 0), 0) / acceptedRows.length
      : null);
  const groupedRows = visibleRows.reduce<Map<string, AutoSelection[]>>((groups, row) => {
    const key = dateKey(row.matchStartTime);
    const group = groups.get(key) ?? [];
    group.push(row);
    groups.set(key, group);
    return groups;
  }, new Map());
  const workflowFilters: WorkflowFilter[] = [
    { key: 'status', label: 'Status', value: statusFilter === 'all' ? '' : statusFilter, options: STATUS_OPTIONS },
    { key: 'league', label: 'Liga', value: leagueFilter === 'all' ? '' : leagueFilter, options: [{ value: '', label: 'Alla ligor' }, ...leagues.map((league) => ({ value: league, label: league }))] },
    { key: 'stat', label: 'Statistik', value: serverQuery.stat ?? '', options: STAT_OPTIONS },
    { key: 'scope', label: 'Lag', value: serverQuery.scope ?? '', options: SCOPE_OPTIONS },
    { key: 'period', label: 'Period', value: serverQuery.period ?? '', options: PERIOD_OPTIONS },
    { key: 'direction', label: 'Riktning', value: serverQuery.direction ?? '', options: DIRECTION_OPTIONS },
    { key: 'checkpoint', label: 'När spelet togs', value: serverQuery.checkpoint ?? '', options: CHECKPOINT_OPTIONS },
  ];
  const changeWorkflowFilter = (key: string, value: string) => key === 'league' ? setLeagueFilter(value || 'all') : setSearchParams(patchSearchParams(searchParams, { [key]: value }, { resetOffset: true }));
  const changePageLimit = (value: number) => setSearchParams(patchSearchParams(searchParams, { limit: value }, { resetOffset: true }));

  return (
    <div className="page-stack auto-page">
      <PageHeader eyebrow="Äldre modeller" title="Spel & resultat" subtitle="Alla spel från modellen V6: hur de gick och om de slog oddset strax före start. Bara på papper, inga riktiga pengar." />

      <section className="metric-tile-grid metric-tile-grid--4 old-totals" aria-label="Spel- och resultatsammanfattning">
        <MetricTile label="Väntar" value={openObservationCount} detail="Inte avgjorda än" />
        <MetricTile label="Avgjorda spel" value={settledObservationCount} detail={`${wonObservationCount} vunna · ${lostObservationCount} förlorade`} />
        <MetricTile label="Resultat" value={roi === null ? '—' : formatExpectedRoi(roi)} detail={roi === null ? 'Inga avgjorda spel' : `${formatPnl(totalPnl)} totalt`} tone={roi === null ? 'neutral' : roi < 0 ? 'bad' : 'good'} />
        <MetricTile label="Mot sista oddset" value={formatClv(averageAcceptedClvPct)} detail={acceptedClvCount === 0 ? 'Väntar på oddset strax före start' : `Slog det ${beatClosingLineCount} av ${acceptedClvCount} gånger`} tone={(averageAcceptedClvPct ?? 0) < 0 ? 'bad' : averageAcceptedClvPct ? 'good' : 'neutral'} />
      </section>

      <Choice label="Modellversion" value={familyFilter} onChange={(value) => { setFamilyFilter(value); setLeagueFilter('all'); }} options={[['v6', `V6 (${v6Count})`], ['legacy', `Äldre än V6 (${legacyCount})`], ['all', `Alla (${allCount})`]]} />
      <WorkflowFilters filters={workflowFilters} pageLimit={pageLimit} onFilterChange={changeWorkflowFilter} onPageLimitChange={changePageLimit} />

      {query.data.selections.length === 0 ? <StateNotice state="empty" title="Inga spel" detail="Det finns inga sparade spel här." /> : visibleRows.length === 0 ? (
        <StateNotice state="empty" title="Inga spel matchar" detail="Ändra modell, status eller liga för att se andra spel." />
      ) : (
        <section className="old-bet-days" aria-label="Spel & resultat">
          {[...groupedRows.entries()].map(([key, rows]) => (
            <section key={key}>
              <h2>{dateHeading(rows[0]?.matchStartTime ?? null)}</h2>
              <OldBetList
                rows={rows}
                label={`Spel ${dateHeading(rows[0]?.matchStartTime ?? null)}`}
                when={formatTime}
                numbers={(bet) => {
                  const row = bet as AutoSelection;
                  return [
                    { label: 'Odds', value: <OddsMovement row={row} /> },
                    { label: 'Chans', value: row.predictedWinProbability === null ? '—' : formatProbability(row.predictedWinProbability) },
                    { label: 'EV', value: (
                      <PriceSensitivity
                        checkpointLabel={formatCheckpoint(row.bestSnapshotLabel ?? row.snapshotLabel) ?? 'okänd tid'}
                        expectedRoiUnits={row.expectedRoiUnits}
                        observationCount={observationCount(row)}
                        predictedWinProbability={row.predictedWinProbability}
                        selectedOdds={row.selectedOdds}
                        selectionLabel={`${row.homeTeamName ?? 'Hemmalag'} mot ${row.awayTeamName ?? 'bortalag'} · ${oldBetName(row)}`}
                      />
                    ) },
                  ];
                }}
              />
            </section>
          ))}
        </section>
      )}
      {(separatedRows > 0 || query.data.collapsedDuplicateCount > 0) && (
        <p className="habit-note" role="status">Samma spel kan ha tagits flera gånger före en match: {query.data.observationCount ?? query.data.summary.total} spel ligger här på {query.data.count} rader. {separatedRows} testspel och {query.data.collapsedDuplicateCount} dubbletter är inte med.</p>
      )}
      <nav className="workflow-pagination" aria-label="Sidindelning Spel & resultat">
        <button
          type="button"
          onClick={() => setSearchParams(patchSearchParams(searchParams, { offset: Math.max(0, pageOffset - pageLimit) }))}
          disabled={pageOffset === 0}
        >
          Föregående sida
        </button>
        <span>Rad {pageOffset + 1}–{pageOffset + query.data.selections.length}</span>
        <button
          type="button"
          onClick={() => setSearchParams(patchSearchParams(searchParams, { offset: pageOffset + pageLimit }))}
          disabled={!query.data.page.hasMore}
        >
          Nästa sida
        </button>
      </nav>
    </div>
  );
}

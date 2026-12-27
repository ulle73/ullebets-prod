import type { FormulaPerformanceQuery } from '../data/api';
import { formatCheckpoint } from '../domain/formatters';
import type { FormulaPerformanceFacet, FormulaPerformanceResponse } from '../domain/types';
import { CHECKPOINT_OPTIONS, DIRECTION_OPTIONS, PERIOD_OPTIONS, SCOPE_OPTIONS, STAT_OPTIONS } from '../domain/workflow-filter-options';
import { WorkflowFilters, type FilterOption } from './WorkflowFilters';

const STATUS_OPTIONS: FilterOption[] = [
  { value: '', label: 'Alla spel' }, { value: 'open', label: 'Väntar' }, { value: 'settled', label: 'Avgjorda' }, { value: 'won', label: 'Vunna' },
  { value: 'lost', label: 'Förlorade' }, { value: 'push', label: 'Pengarna tillbaka' }, { value: 'excluded', label: 'Räknas inte' },
];

/** Only what there is something to see for, by the names used on the other pages. */
function named(known: FilterOption[], facets: FormulaPerformanceFacet[]): FilterOption[] {
  const names = new Map(known.map((option) => [option.value, option.label]));
  return [...known.filter((option) => option.value === ''), ...facets.map((facet) => ({ value: facet.value, label: names.get(facet.value) ?? formatCheckpoint(facet.value) ?? facet.label }))];
}

export function FormulaPerformanceFilters({ query, facets, pageLimit, onChange, onPageLimitChange }: {
  query: FormulaPerformanceQuery; facets: FormulaPerformanceResponse['facets']; pageLimit: number; onChange: (key: string, value: string) => void; onPageLimitChange: (value: number) => void;
}) {
  const all = (label: string): FilterOption[] => [{ value: '', label }];
  return (
    <WorkflowFilters
      pageLimit={pageLimit}
      onFilterChange={onChange}
      onPageLimitChange={onPageLimitChange}
      filters={[
        { key: 'formula', label: 'Formel', value: query.formula ?? '', options: named(all('Alla formler'), facets.formulas) },
        { key: 'stat', label: 'Statistik', value: query.stat ?? '', options: named(STAT_OPTIONS, facets.stats) },
        { key: 'scope', label: 'Lag', value: query.scope ?? '', options: named(SCOPE_OPTIONS, facets.scopes) },
        { key: 'period', label: 'Period', value: query.period ?? '', options: named(PERIOD_OPTIONS, facets.periods) },
        { key: 'checkpoint', label: 'När oddset hämtades', value: query.checkpoint ?? '', options: named(CHECKPOINT_OPTIONS, facets.checkpoints) },
        { key: 'direction', label: 'Riktning', value: query.direction ?? '', options: named(DIRECTION_OPTIONS, facets.directions) },
        { key: 'league', label: 'Liga', value: query.league ?? '', options: named(all('Alla ligor'), facets.leagues) },
        { key: 'status', label: 'Status', value: query.status ?? '', options: STATUS_OPTIONS },
      ]}
    />
  );
}

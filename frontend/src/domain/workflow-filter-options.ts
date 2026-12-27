import type { FilterOption } from '../components/WorkflowFilters';

export const STAT_OPTIONS: FilterOption[] = [
  { value: '', label: 'All statistik' },
  { value: 'shotsOnGoal', label: 'Skott på mål' },
  { value: 'totalShots', label: 'Skott' },
  { value: 'cornerKicks', label: 'Hörnor' },
  { value: 'yellowCards', label: 'Gula kort' },
  { value: 'freeKicks', label: 'Frisparkar' },
  { value: 'fouls', label: 'Fouls' },
  { value: 'totalTackle', label: 'Tacklingar' },
  { value: 'offsides', label: 'Offsides' },
  { value: 'goalKicks', label: 'Insparkar' },
  { value: 'throwIns', label: 'Inkast' },
];

export const PERIOD_OPTIONS: FilterOption[] = [
  { value: '', label: 'Alla perioder' },
  { value: 'ALL', label: 'Hela matchen' },
  { value: '1ST', label: '1:a halvlek' },
  { value: '2ND', label: '2:a halvlek' },
];

export const SCOPE_OPTIONS: FilterOption[] = [
  { value: '', label: 'Båda och totalt' },
  { value: 'home', label: 'Hemmalaget' },
  { value: 'away', label: 'Bortalaget' },
  { value: 'total', label: 'Totalt' },
];

export const DIRECTION_OPTIONS: FilterOption[] = [
  { value: '', label: 'Alla riktningar' },
  { value: 'over', label: 'Över' },
  { value: 'under', label: 'Under' },
];

export const CHECKPOINT_OPTIONS: FilterOption[] = [
  { value: '', label: 'Alla tider' },
  { value: 'T_MINUS_3D', label: '3 dagar före' },
  { value: 'T_MINUS_2D', label: '2 dagar före' },
  { value: 'T_MINUS_1D', label: '1 dag före' },
  { value: 'T_MINUS_12H', label: '12 timmar före' },
  { value: 'T_MINUS_2H', label: '2 timmar före' },
  { value: 'T_MINUS_30M', label: '30 minuter före' },
  { value: 'T_MINUS_10M', label: '10 minuter före' },
];

export const RESULT_STATUS_OPTIONS: FilterOption[] = [
  { value: '', label: 'Alla spel' },
  { value: 'settled', label: 'Avgjorda' },
];

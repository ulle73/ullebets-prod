export type StatKey = 'shotsOnGoal' | 'totalShots' | 'cornerKicks' | 'yellowCards' | 'freeKicks' | 'fouls' | 'totalTackle' | 'offsides' | 'goalKicks' | 'throwIns';
export type PeriodKey = 'ALL' | '1ST' | '2ND';
export type ScopeKey = 'home' | 'away' | 'total';
export type ClosingQuality = 't10' | 't30_fallback' | null;

const statLabels: Record<StatKey, string> = {
  shotsOnGoal: 'Skott på mål',
  totalShots: 'Skott',
  cornerKicks: 'Hörnor',
  yellowCards: 'Gula kort',
  freeKicks: 'Frisparkar',
  fouls: 'Fouls',
  totalTackle: 'Tacklingar',
  offsides: 'Offsides',
  goalKicks: 'Insparkar',
  throwIns: 'Inkast',
};

const periodLabels: Record<PeriodKey, string> = {
  ALL: 'Match',
  '1ST': '1:a halvlek',
  '2ND': '2:a halvlek',
};

const scopeLabels: Record<ScopeKey, string> = {
  home: 'Hemmalaget',
  away: 'Bortalaget',
  total: 'Totalt',
};

function decimalPercent(value: number): string {
  return (value * 100).toLocaleString('sv-SE', {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
}

export function formatProbability(value: number | null): string {
  return value === null ? 'Saknas' : `${decimalPercent(value)} %`;
}

export function formatExpectedRoi(value: number | null): string {
  if (value === null) return 'EV saknas';
  const formatted = decimalPercent(value);
  return `${value > 0 ? '+' : ''}${formatted} %`;
}

export function formatClv(value: number | null): string {
  if (value === null) return 'CLV saknas';
  // V2 stores clv_pct in percentage points, unlike model probabilities and EV.
  const formatted = value.toLocaleString('sv-SE', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  return `${value > 0 ? '+' : ''}${formatted} %`;
}

export function formatClosingQuality(value: ClosingQuality): string {
  if (value === 't10') return 'Officiell T-10';
  if (value === 't30_fallback') return 'T-30 fallback';
  return 'Closing saknas';
}

export function formatStat(value: StatKey): string {
  return statLabels[value];
}

export function formatPeriod(value: PeriodKey): string {
  return periodLabels[value];
}

export function formatScope(value: ScopeKey): string {
  return scopeLabels[value];
}

/** "Hörnor · 1:a halvlek · Bortalaget"; a key without a name is shown as it is. */
export function formatMarket(stat: string | null | undefined, period: string | null | undefined, scope: string | null | undefined): string {
  const name = (labels: Record<string, string>, key: string | null | undefined) => (key ? labels[key] ?? key : null);
  return [name(statLabels, stat), name(periodLabels, period), name(scopeLabels, scope)].filter(Boolean).join(' · ');
}

export function formatOdds(value: number | null): string {
  return value === null ? 'Odds saknas' : value.toLocaleString('sv-SE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function formatKickoff(iso: string): string {
  return new Intl.DateTimeFormat('sv-SE', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Stockholm' }).format(new Date(iso));
}

const CHECKPOINT_UNITS: Record<string, [one: string, many: string]> = { D: ['dag', 'dagar'], H: ['timme', 'timmar'], M: ['minut', 'minuter'] };

/** "T_MINUS_3D" as "3 dagar före". */
export function formatCheckpoint(value: string | null | undefined): string | null {
  const [, count, unit] = /^T(?:_MINUS_|-)(\d+)([DHM])$/.exec(value ?? '') ?? [];
  const names = CHECKPOINT_UNITS[unit ?? ''];
  return count && names ? `${count} ${names[count === '1' ? 0 : 1]} före` : null;
}

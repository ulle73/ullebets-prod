import { ExternalLink } from 'lucide-react';
import { EntityLink } from './EntityLink';
import type { ForwardResult } from '../domain/types';
import { formatMarket, formatOdds } from '../domain/formatters';

function units(value: number | null): string {
  if (value === null) return '—';
  return `${value > 0 ? '+' : ''}${value.toLocaleString('sv-SE', { maximumFractionDigits: 2 })} u`;
}

function officialClv(row: ForwardResult): string {
  if ((row.officialClvCount ?? 0) > 0 && row.averageClvPct !== null && row.averageClvPct !== undefined) {
    const value = `${row.averageClvPct > 0 ? '+' : ''}${row.averageClvPct.toLocaleString('sv-SE', { maximumFractionDigits: 2 })} %`;
    return `CLV snitt ${value} · slår ${row.beatClosingLineCount ?? 0}/${row.officialClvCount}`;
  }
  if (!row.officialClv || row.clvPct === null) return 'CLV saknas';
  const value = `${row.clvPct > 0 ? '+' : ''}${row.clvPct.toLocaleString('sv-SE', { maximumFractionDigits: 2 })} %`;
  return `CLV ${value}${row.closingOdds === null ? '' : ` · close ${formatOdds(row.closingOdds)}`}`;
}

function checkpointLabel(value: string | null | undefined): string {
  return value?.replace('T_MINUS_', 'T-').replace(/M$/, 'm').replace(/H$/, 'H').replace(/D$/, 'D') ?? 'saknas';
}

function resultLabel(row: ForwardResult): string {
  if (row.settlementResult === 'win') return 'Vinst';
  if (row.settlementResult === 'loss') return 'Förlust';
  if (row.settlementResult === 'push') return 'Push';
  const status = row.settlementResult ?? row.resultLoopStatus;
  return status === 'open' ? 'Inte avgjort' : status ?? '—';
}

const DIRECTIONS: Record<string, string> = { over: 'Över', under: 'Under' };

interface ForwardResultTableProps {
  rows: ForwardResult[];
  ariaLabel?: string;
}

export function ForwardResultTable({ rows, ariaLabel = 'Forward-resultat' }: ForwardResultTableProps) {
  return (
    <section className="result-table" aria-label={ariaLabel}>
      {rows.map((row, index) => {
        const matchLabel = `${row.homeTeamName ?? 'Okänt lag'} – ${row.awayTeamName ?? 'Okänt lag'}`;
        return (
          <article className="result-row" key={row.resultLoopKey ?? `${row.matchKey ?? 'result'}:${index}`}>
            <div className="result-row__identity">
              <EntityLink kind="league" id={row.leagueKey} className="eyebrow">{row.leagueName ?? 'Liga saknas'}</EntityLink>
              <strong>
                <EntityLink kind="team" id={row.homeTeamKey}>{row.homeTeamName ?? 'Okänt lag'}</EntityLink>
                <span aria-hidden="true"> – </span>
                <EntityLink kind="team" id={row.awayTeamKey}>{row.awayTeamName ?? 'Okänt lag'}</EntityLink>
              </strong>
              <small>{formatMarket(row.statKey, row.period, row.scope)}</small>
              <small>{row.observationCount ?? 1} obs · bäst {checkpointLabel(row.bestSnapshotLabel ?? row.snapshotLabel)}</small>
              <EntityLink kind="match" id={row.matchKey} className="quiet-link" ariaLabel={`Öppna ${matchLabel}`}>
                <ExternalLink size={13} aria-hidden="true" />Matchdetalj
              </EntityLink>
            </div>
            <span>{row.direction ? DIRECTIONS[row.direction.toLowerCase()] ?? row.direction : '—'} {row.lineValue?.toLocaleString('sv-SE') ?? '—'}</span>
            <span>{resultLabel(row)}</span>
            <span>{units(row.roiUnits)}</span>
            <span>{officialClv(row)}</span>
          </article>
        );
      })}
    </section>
  );
}

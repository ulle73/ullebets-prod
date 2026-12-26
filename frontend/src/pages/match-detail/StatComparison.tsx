import type { CSSProperties } from 'react';
import type { StatComparisonRow as StatView } from './view-model';

/** Passes need no decimals and xG needs two; every number in a row has the same, so that they can be compared. */
function decimals(row: StatView): number {
  if (row.key === 'expectedGoals') return 2;
  return Math.max(...[row.home, row.away].flatMap((team) => [team.for.value ?? 0, team.against.value ?? 0])) >= 100 ? 0 : 1;
}

function formatValue(value: number | null, digits: number): string {
  if (value === null) return '—';
  return new Intl.NumberFormat('sv-SE', { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value);
}

function abbreviation(name: string | null, fallback: string): string {
  return name?.replace(/[^\p{L}\p{N}]/gu, '').slice(0, 3).toLocaleUpperCase('sv-SE') || fallback;
}

function Delta({ delta, digits, homeName, awayName }: { delta: StatView['forDelta']; digits: number; homeName: string | null; awayName: string | null }) {
  if (delta.leader === 'missing' || delta.value === null) return <span className="stat-delta stat-delta--missing">—</span>;
  if (delta.leader === 'equal' || Number(delta.value.toFixed(digits)) === 0) return <span className="stat-delta stat-delta--equal">=</span>;
  const team = delta.leader === 'home' ? abbreviation(homeName, 'HEM') : abbreviation(awayName, 'BOR');
  return <span className={`stat-delta stat-delta--${delta.leader}`}>{team} +{formatValue(delta.value, digits)}</span>;
}

function Rank({ value }: { value: number | null }) {
  return <span className="stat-rank">{value === null ? '—' : `#${value}`}</span>;
}

function Bar({ ratio, leagueRatio, direction, tone }: { ratio: number | null; leagueRatio: number | null; direction: 'home' | 'away'; tone: 'for' | 'against' }) {
  const style = {
    '--bar-value': `${(ratio ?? 0) * 100}%`,
    '--league-value': `${(leagueRatio ?? 0) * 100}%`,
  } as CSSProperties;
  return (
    <span className={`opposing-bar opposing-bar--${direction} opposing-bar--${tone}`} style={style} aria-hidden="true">
      <span className="opposing-bar__fill" />
      {leagueRatio !== null ? <span className="opposing-bar__league" /> : null}
    </span>
  );
}

function TeamWing({ team, digits, direction }: { team: StatView['home']; digits: number; direction: 'home' | 'away' }) {
  const values = (
    <span className="stat-wing__values">
      <span><strong>{formatValue(team.for.value, digits)}</strong><Rank value={team.for.rank} /></span>
      <span><strong>{formatValue(team.against.value, digits)}</strong><Rank value={team.against.rank} /></span>
    </span>
  );
  const bars = (
    <span className="stat-wing__bars">
      <Bar ratio={team.for.ratio} leagueRatio={team.for.leagueRatio} direction={direction} tone="for" />
      <Bar ratio={team.against.ratio} leagueRatio={team.against.leagueRatio} direction={direction} tone="against" />
    </span>
  );
  return <span className={`stat-wing stat-wing--${direction}`} role="cell">{direction === 'home' ? <>{bars}{values}</> : <>{values}{bars}</>}</span>;
}

export function StatComparison({ rows, homeName, awayName }: { rows: StatView[]; homeName: string | null; awayName: string | null }) {
  return (
    <div className="stat-comparison" role="table" aria-label="Lagstatistik för och emot">
      <div className="stat-comparison__legend" role="row">
        <strong role="columnheader">{homeName ?? 'Hemmalag'}{homeName && <small>hemma</small>}</strong>
        <span className="stat-legend-items" role="columnheader">
          <span><i className="legend-swatch legend-swatch--for" />För</span>
          <span><i className="legend-swatch legend-swatch--against" />Emot</span>
          <span className="stat-legend-league"><i className="legend-tick" />Ligasnitt</span>
          <span><i className="legend-rank">#</i>Plats, 1 är flest</span>
        </span>
        <strong role="columnheader">{awayName ?? 'Bortalag'}{awayName && <small>borta</small>}</strong>
      </div>
      <div className="stat-comparison__body" role="rowgroup">
        {rows.map((row) => (
          <div className="stat-comparison__row" role="row" key={row.key}>
            <TeamWing team={row.home} digits={decimals(row)} direction="home" />
            <span className="stat-comparison__metric" role="rowheader">
              <strong>{row.label}</strong>
              <span>
                <span className="stat-side" data-side="För"><Delta delta={row.forDelta} digits={decimals(row)} homeName={homeName} awayName={awayName} /></span>
                <span className="stat-side" data-side="Emot"><Delta delta={row.againstDelta} digits={decimals(row)} homeName={homeName} awayName={awayName} /></span>
              </span>
            </span>
            <TeamWing team={row.away} digits={decimals(row)} direction="away" />
          </div>
        ))}
      </div>
    </div>
  );
}

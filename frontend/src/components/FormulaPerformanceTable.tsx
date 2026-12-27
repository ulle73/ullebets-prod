import type { FormulaPerformanceMetrics } from '../domain/types';

const number = (value: number, digits: number) => value.toLocaleString('sv-SE', { minimumFractionDigits: digits, maximumFractionDigits: digits });
function percentage(value: number | null): string {
  if (value === null) return '—';
  return `${value > 0 ? '+' : value < 0 ? '−' : ''}${number(Math.abs(value), 1)} %`;
}

export function FormulaPerformanceTable({ groups }: { groups: FormulaPerformanceMetrics[] }) {
  return (
    <div className="bet-table old-formulas">
      <table aria-label="Alla äldre formler">
        <thead><tr><th scope="col">Formel</th><th scope="col">Resultat</th><th scope="col">Slog sista oddset</th><th scope="col">Fel i snitt</th></tr></thead>
        <tbody>
          {groups.map((group) => (
            <tr key={group.formulaId ?? group.formulaLabel}>
              <th scope="row">
                {group.formulaLabel ?? group.formulaId ?? 'Okänd formel'}
                <span>{group.settledBets.toLocaleString('sv-SE')} spel, {group.uniqueSettledMatches} matcher</span>
                {group.evidenceLevel === 'early' && <span>För få spel för att säga något</span>}
              </th>
              <td className={group.roiPct === null ? undefined : group.roiPct >= 0 ? 'is-won' : 'is-lost'}>{percentage(group.roiPct)}</td>
              <td>{group.clvBeatRatePct === null ? '—' : `${number(group.clvBeatRatePct, 0)} %`}</td>
              <td>{group.brierScore === null ? '—' : number(group.brierScore, 3)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

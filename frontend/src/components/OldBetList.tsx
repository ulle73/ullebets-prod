import { ChevronRight } from 'lucide-react';
import type { ReactNode } from 'react';
import { formatCheckpoint, formatMarket } from '../domain/formatters';
import type { AutoSelection, ForwardResult } from '../domain/types';
import { EntityLink } from './EntityLink';

type OldBet = AutoSelection | ForwardResult;
export type OldBetOutcome = 'win' | 'loss' | 'push' | 'excluded' | 'open';
export interface OldBetNumber { label: string; value: ReactNode; }

const OUTCOMES: Record<OldBetOutcome, string> = { win: 'Vinst', loss: 'Förlust', push: 'Pengarna tillbaka', excluded: 'Räknas inte', open: 'Inte avgjort' };
const number = (value: number, digits = 2) => value.toLocaleString('sv-SE', { minimumFractionDigits: digits, maximumFractionDigits: digits }).replace('-', '−');

export function outcomeOf(bet: OldBet): OldBetOutcome {
  if (bet.invalidForModel || bet.validForPerformance === false || ('resultStatus' in bet && bet.resultStatus === 'excluded') || ('validForForwardEvaluation' in bet && bet.validForForwardEvaluation === false)) return 'excluded';
  const result = bet.settlementResult;
  return result === 'win' || result === 'loss' || result === 'push' ? result : 'open';
}

/** "Under 5,5 hörnor": what the bet was, the way it is said. */
export function oldBetName(bet: Pick<OldBet, 'direction' | 'lineValue' | 'statKey'>): string {
  const way = bet.direction?.toLowerCase() === 'over' ? 'Över' : bet.direction?.toLowerCase() === 'under' ? 'Under' : 'Lina';
  return `${way} ${bet.lineValue?.toLocaleString('sv-SE') ?? '—'} ${formatMarket(bet.statKey, null, null).toLocaleLowerCase('sv-SE')}`;
}

function closing(bet: OldBet): string | null {
  const change = bet.clvPct;
  if (!(bet.acceptedClv ?? bet.officialClv) || change === null || change === undefined) return null;
  const size = `${number(Math.abs(change), 1)} %`;
  return change > 0 ? `Slog sista oddset med ${size}` : change < 0 ? `Sista oddset var bättre (−${size})` : 'Samma som sista oddset';
}

/** One row for each bet of the older models, the same on every page and every width. */
export function OldBetList({ rows, label, when, numbers }: { rows: OldBet[]; label: string; when: (iso: string) => string; numbers: (bet: OldBet) => OldBetNumber[] }) {
  return (
    <ul className="old-bets" aria-label={label}>
      {rows.map((bet, index) => {
        const outcome = outcomeOf(bet);
        const home = bet.homeTeamName ?? 'Okänt lag';
        const away = bet.awayTeamName ?? 'Okänt lag';
        const count = bet.observationCount ?? 1;
        const best = formatCheckpoint(bet.bestSnapshotLabel ?? bet.snapshotLabel);
        const part = bet.period && bet.period !== 'ALL' ? formatMarket(null, bet.period, null) : null;
        const whose = bet.scope === 'home' ? home : bet.scope === 'away' ? away : 'Båda lagen';
        const settled = outcome === 'win' || outcome === 'loss' || outcome === 'push';
        const units = bet.pnlUnits;
        return (
          <li className="old-bet" key={bet.selectionKey ?? `${bet.matchKey ?? 'bet'}:${index}`}>
            <div className="old-bet__what">
              <strong>{oldBetName(bet)}</strong>
              <span>{[whose, part].filter(Boolean).join(' · ')}</span>
              <small>
                {bet.matchStartTime && <time dateTime={bet.matchStartTime}>{when(bet.matchStartTime)}</time>}{' '}
                <EntityLink kind="team" id={bet.homeTeamKey}>{home}</EntityLink> – <EntityLink kind="team" id={bet.awayTeamKey}>{away}</EntityLink>, <EntityLink kind="league" id={bet.leagueKey}>{bet.leagueName ?? 'okänd liga'}</EntityLink>
              </small>
            </div>
            <dl className="old-bet__numbers">{numbers(bet).map((item) => <div key={item.label}><dt>{item.label}</dt><dd>{item.value}</dd></div>)}</dl>
            <div className="old-bet__result">
              <strong className={`old-bet__outcome old-bet__outcome--${outcome}`}>{OUTCOMES[outcome]}</strong>
              {settled && <span>{[typeof bet.actualValue === 'number' && `Det blev ${bet.actualValue.toLocaleString('sv-SE')}`, typeof units === 'number' && `${units > 0 ? '+' : ''}${number(units)} u`].filter(Boolean).join(' · ')}</span>}
              {closing(bet) && <span>{closing(bet)}</span>}
              <small>{count > 1 ? `Spelat ${count} gånger${best ? `, bäst ${best}` : ''}` : best ? `Spelat ${best}` : 'Spelat en gång'}</small>
            </div>
            <EntityLink kind="match" id={bet.matchKey} className="old-bet__open" ariaLabel={`Öppna ${home} – ${away}`}><ChevronRight size={17} aria-hidden="true" /></EntityLink>
          </li>
        );
      })}
    </ul>
  );
}

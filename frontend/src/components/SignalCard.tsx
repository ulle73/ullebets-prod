import { ArrowDownRight, ArrowUpRight } from 'lucide-react';
import type { MatchupEntry } from '../domain/types';
import { EntityLink } from './EntityLink';
import { MarketBiasIndicator } from './MarketBiasIndicator';
import { MatchupEvaluation } from './MatchupEvaluation';

interface SignalCardProps {
  signal: MatchupEntry;
  rankTotal?: number;
}

export function whose(signal: MatchupEntry): string {
  if (signal.scope === 'home') return signal.homeTeamName ?? 'Hemmalaget';
  if (signal.scope === 'away') return signal.awayTeamName ?? 'Bortalaget';
  return 'Båda lagen';
}

export function SignalCard({ signal, rankTotal }: SignalCardProps) {
  const isOver = signal.condition === 'OVER';
  const DirectionIcon = isOver ? ArrowUpRight : ArrowDownRight;

  return (
    <article className={`signal-card signal-card--${signal.condition.toLowerCase()}`}>
      <header className="signal-card__header">
        <div>
          <EntityLink kind="league" id={signal.leagueKey} className="signal-card__league">
            {signal.leagueName ?? 'Liga saknas'}
          </EntityLink>
          <strong className="signal-card__match">
            <EntityLink kind="team" id={signal.homeTeamKey}>{signal.homeTeamName ?? 'Okänt lag'}</EntityLink>
            <span aria-hidden="true"> – </span>
            <EntityLink kind="team" id={signal.awayTeamKey}>{signal.awayTeamName ?? 'Okänt lag'}</EntityLink>
          </strong>
        </div>
        <div className="matchup-score" aria-label="Rankingpoäng, inte sannolikhet" title="Sorteringspoäng för dagens matchup-ranking, inte en sannolikhet">
          <span>Poäng</span>
          <strong>{signal.score === null ? '—' : signal.score.toLocaleString('sv-SE', { minimumFractionDigits: 1, maximumFractionDigits: 1 })}</strong>
        </div>
      </header>

      <div className="matchup-claim">
        <DirectionIcon size={18} aria-hidden="true" />
        <div>
          <strong>{isOver ? 'Fler' : 'Färre'} {(signal.statLabel ?? signal.statKey ?? 'okänd statistik').toLocaleLowerCase('sv-SE')} än snittet</strong>
          <span>{[whose(signal), signal.periodLabel ?? signal.period].filter(Boolean).join(' · ')}</span>
          <small>{signal.leagueBaseline !== null && `Ligans snitt är ${signal.leagueBaseline.toLocaleString('sv-SE', { maximumFractionDigits: 1 })}. `}{signal.rankingWindowMatches !== null && `Räknat på lagens ${signal.rankingWindowMatches} senaste matcher.`}</small>
        </div>
      </div>

      {signal.marketBias?.profiles.length ? <MarketBiasIndicator bias={signal.marketBias} leagueBaseline={signal.leagueBaseline} /> : null}

      <MatchupEvaluation signal={signal} />

      <footer className="signal-card__footer">
        {signal.rankPosition !== null ? <span>#{signal.rankPosition}{rankTotal ? ` av ${rankTotal}` : ''}</span> : null}
        <EntityLink kind="match" id={signal.matchKey} className="quiet-link" ariaLabel={`Öppna ${signal.homeTeamName ?? 'okänt lag'} – ${signal.awayTeamName ?? 'okänt lag'}`}>Öppna matchen</EntityLink>
      </footer>
    </article>
  );
}

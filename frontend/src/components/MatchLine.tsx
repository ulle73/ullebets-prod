import { useState } from 'react';
import { Link } from 'react-router-dom';
import { usePrefetchMatch } from '../data/queries';
import { formatKickoff } from '../domain/formatters';
import { matchStage, STAGE_NAME } from '../domain/match-clock';
import { matchDetailPath, publicMatchId } from '../domain/match-route';
import type { MatchSummary } from '../domain/types';
import { TeamCrest } from './TeamCrest';

function middle(match: MatchSummary): string {
  if (match.homeScore !== null && match.awayScore !== null) return `${match.homeScore}–${match.awayScore}`;
  if (match.state === 'postponed') return 'Uppskjuten';
  if (match.state === 'cancelled') return 'Inställd';
  return match.startTime ? formatKickoff(match.startTime) : '–';
}

export function MatchLine({ match }: { match: MatchSummary & { bets?: number } }) {
  const prefetch = usePrefetchMatch();
  const [now] = useState(() => Date.now());
  const stage = matchStage(match, now);
  const load = () => prefetch(publicMatchId(match.matchKey));
  return (
    <li>
      <Link className="match-line" to={matchDetailPath(match.matchKey)} onPointerEnter={load} onFocus={load}>
        <span className="match-line__team"><strong>{match.homeTeamName}</strong><TeamCrest name={match.homeTeamName} teamKey={match.homeTeamKey} /></span>
        <span className="match-line__middle">{middle(match)}{stage && <small className={`match-stage match-stage--${stage}`}>{stage === 'live' ? STAGE_NAME.live : <>Väntar<span> på resultat</span></>}</small>}</span>
        <span className="match-line__team match-line__team--away"><TeamCrest name={match.awayTeamName} teamKey={match.awayTeamKey} /><strong>{match.awayTeamName}</strong></span>
        <span className="match-line__bets">{(match.bets ?? 0) > 0 && <span className="bet-badge bet-badge--played">{match.bets} spel</span>}</span>
      </Link>
    </li>
  );
}

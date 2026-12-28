import { Link } from 'react-router-dom';
import { dayName, matchName, when, type CountBet } from '../domain/count-bets';
import { formatKickoff } from '../domain/formatters';
import { matchDetailPath } from '../domain/match-route';
import { TeamCrest } from './TeamCrest';

/** Crests, teams and kickoff above the bets of one match. hasPage: false for leagues followed for corners only. */
export function MatchHead({ match, showDay = false, hasPage = true }: { match: Pick<CountBet, 'matchKey' | 'homeTeamKey' | 'awayTeamKey' | 'homeTeamName' | 'awayTeamName' | 'leagueName' | 'startTime'>; showDay?: boolean; hasPage?: boolean }) {
  const content = (
    <>
      <span className="bet-match__crests"><TeamCrest name={match.homeTeamName} teamKey={match.homeTeamKey} /><TeamCrest name={match.awayTeamName} teamKey={match.awayTeamKey} /></span>
      <span className="bet-match__name"><strong>{matchName(match)}</strong><span>{match.leagueName}</span></span>
      <time dateTime={match.startTime}>{showDay && dayName(match.startTime) !== 'I dag' ? when(match.startTime) : formatKickoff(match.startTime)}</time>
    </>
  );
  return hasPage ? <Link className="bet-match__head" to={matchDetailPath(match.matchKey)}>{content}</Link> : <div className="bet-match__head">{content}</div>;
}

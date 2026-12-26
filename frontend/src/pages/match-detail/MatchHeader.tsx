import { useState } from 'react';
import { PageTitle } from '../../components/PageTitle';
import { ArrowLeft, Clock3 } from 'lucide-react';
import { Link } from 'react-router-dom';
import { TeamCrest } from '../../components/TeamCrest';
import { AddToCalendar } from '../../components/AddToCalendar';
import { canRemind } from '../../domain/calendar';
import { matchStage, STAGE_NAME } from '../../domain/match-clock';
import type { MatchSummary, TeamProfileSummary } from '../../domain/types';
import { ordinal, type MatchContext, type Place } from '../../domain/recent';
import type { MatchPeriod } from './view-model';

function kickoff(iso: string | null): string | null {
  if (!iso) return null;
  return new Intl.DateTimeFormat('sv-SE', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Europe/Stockholm',
  }).format(new Date(iso));
}

function TeamIdentity({
  name,
  teamKey,
  imageUrl,
  profile,
  place,
  side,
}: {
  name: string | null;
  teamKey: string | null;
  imageUrl: string | null | undefined;
  profile: TeamProfileSummary | null;
  place?: Place | null | undefined;
  side: 'home' | 'away';
}) {
  const content = (
    <>
      <TeamCrest name={name} imageUrl={imageUrl} teamKey={teamKey} size="lg" className="match-team__crest" />
      <span className="match-team__copy">
        <strong>{name ?? 'Okänt lag'}</strong>
        <small>{place ? `${ordinal(place.position)}, ${place.points} poäng` : profile ? `${profile.sampleSize} matcher` : 'Profil saknas'}</small>
      </span>
    </>
  );
  return teamKey ? <Link className={`match-team match-team--${side}`} to={`/lag/${encodeURIComponent(teamKey)}`}>{content}</Link> : <div className={`match-team match-team--${side}`}>{content}</div>;
}

export const PERIODS: Array<{ value: MatchPeriod; label: string; short: string }> = [
  { value: 'ALL', label: 'Hela matchen', short: 'Hela' },
  { value: '1ST', label: 'Första halvlek', short: '1:a' },
  { value: '2ND', label: 'Andra halvlek', short: '2:a' },
];

export function MatchHeader({
  match,
  homeProfile,
  awayProfile,
  places,
  period,
  onPeriodChange,
  showPeriods = true,
}: {
  match: MatchSummary;
  homeProfile: TeamProfileSummary | null;
  awayProfile: TeamProfileSummary | null;
  places?: MatchContext['places'] | undefined;
  period: MatchPeriod;
  onPeriodChange: (period: MatchPeriod) => void;
  showPeriods?: boolean;
}) {
  const [now] = useState(() => Date.now());
  const stage = matchStage(match, now);
  return (
    <header className="analytics-match-header">
      <Link to="/matcher" className="analytics-back" aria-label="Till matcherna"><ArrowLeft size={18} /></Link>
      <PageTitle name={`${match.homeTeamName} mot ${match.awayTeamName}`} /><h1 className="sr-only">{match.homeTeamName} mot {match.awayTeamName}</h1>
      <div className="analytics-match-header__teams">
        <TeamIdentity name={match.homeTeamName} teamKey={match.homeTeamKey} imageUrl={match.homeTeamImageUrl} profile={homeProfile} place={places?.home} side="home" />
        <div className="analytics-match-header__center">
          <span className="analytics-league">{match.leagueName ?? 'Liga saknas'}</span>
          <strong className="analytics-score">{match.homeScore !== null && match.awayScore !== null ? `${match.homeScore}–${match.awayScore}` : 'VS'}</strong>
          {kickoff(match.startTime) ? <span className="analytics-kickoff"><Clock3 size={13} />{kickoff(match.startTime)}</span> : null}
          {stage && <span className={`match-stage match-stage--${stage}`}>{STAGE_NAME[stage]}</span>}
          {canRemind(match, now) && <AddToCalendar matches={[match]} label="Påminn mig" name={`match-${match.matchKey.replace(/^\D+/, '')}`} />}
        </div>
        <TeamIdentity name={match.awayTeamName} teamKey={match.awayTeamKey} imageUrl={match.awayTeamImageUrl} profile={awayProfile} place={places?.away} side="away" />
      </div>
      <div className="analytics-periods" aria-label="Matchperiod" hidden={!showPeriods}>
        {PERIODS.map((item) => (
          <button
            type="button"
            key={item.value}
            className={period === item.value ? 'is-active' : ''}
            aria-pressed={period === item.value}
            aria-label={item.label}
            onClick={() => onPeriodChange(item.value)}
          >
            <span className="analytics-periods__long">{item.label}</span>
            <span className="analytics-periods__short">{item.short}</span>
          </button>
        ))}
      </div>
    </header>
  );
}

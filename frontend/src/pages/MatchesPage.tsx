import { Search } from 'lucide-react';
import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Choice } from '../components/Choice';
import { StateNotice } from '../components/StateNotice';
import { TeamCrest } from '../components/TeamCrest';
import { usePrefetchMatch, useSchedule } from '../data/queries';
import { dayName, groupBy } from '../domain/count-bets';
import { formatKickoff } from '../domain/formatters';
import { matchDetailPath, publicMatchId } from '../domain/match-route';
import type { ScheduledMatch } from '../domain/types';

const HOUR = 3_600_000;

function middle(match: ScheduledMatch): string {
  if (match.homeScore !== null && match.awayScore !== null) return `${match.homeScore}–${match.awayScore}`;
  if (match.state === 'postponed') return 'Uppskjuten';
  if (match.state === 'cancelled') return 'Inställd';
  return match.startTime ? formatKickoff(match.startTime) : '–';
}

function MatchLine({ match }: { match: ScheduledMatch }) {
  const prefetch = usePrefetchMatch();
  const load = () => prefetch(publicMatchId(match.matchKey));
  return (
    <li>
      <Link className="match-line" to={matchDetailPath(match.matchKey)} onPointerEnter={load} onFocus={load}>
        <span className="match-line__team"><strong>{match.homeTeamName}</strong><TeamCrest name={match.homeTeamName} teamKey={match.homeTeamKey} /></span>
        <span className="match-line__middle">{middle(match)}</span>
        <span className="match-line__team match-line__team--away"><TeamCrest name={match.awayTeamName} teamKey={match.awayTeamKey} /><strong>{match.awayTeamName}</strong></span>
        <span className="match-line__bets">{match.bets > 0 && <span className="bet-badge bet-badge--played">{match.bets} spel</span>}</span>
      </Link>
    </li>
  );
}

export function MatchesPage() {
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState('');
  const [now] = useState(() => Date.now());
  const schedule = useSchedule();
  const played = params.get('visa') === 'spelade';
  const onlyBets = params.get('spel') === 'ja';
  const change = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  };
  const word = search.trim().toLocaleLowerCase('sv-SE');
  // A match counts as played once it has a result, or long after kickoff if the result never came.
  const isPlayed = (match: ScheduledMatch) => match.state === 'finished' || (match.startTime !== null && now - Date.parse(match.startTime) > 3 * HOUR);
  const matches = (schedule.data?.matches ?? []).filter((match) => match.startTime && isPlayed(match) === played && (!onlyBets || match.bets > 0)
    && [match.homeTeamName, match.awayTeamName, match.leagueName].some((name) => name?.toLocaleLowerCase('sv-SE').includes(word)));
  if (played) matches.reverse();

  return (
    <div className="page-stack bets-page">
      <header className="bets-header">
        <h1>Matcher</h1>
        <p>Matcherna vi följer. Klicka på en match för statistik, odds och våra spel.</p>
      </header>
      <div className="bet-filters">
        <Choice label="Kommande eller spelade" value={played ? 'spelade' : ''} onChange={(v) => change('visa', v)} options={[['', 'Kommande'], ['spelade', 'Spelade']]} />
        <Choice label="Alla eller bara med spel" value={onlyBets ? 'ja' : ''} onChange={(v) => change('spel', v)} options={[['', 'Alla matcher'], ['ja', 'Med våra spel']]} />
        <label className="match-search"><Search size={16} aria-hidden="true" /><input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Sök lag eller liga" aria-label="Sök lag eller liga" /></label>
      </div>
      {schedule.isLoading ? <StateNotice state="loading" title="Hämtar matcherna" detail="Det tar bara ett ögonblick." />
        : schedule.isError ? <StateNotice state="failed" title="Matcherna kunde inte hämtas" detail="Försök igen om en stund." />
          : !matches.length ? <StateNotice state="empty" title="Inga matcher här" detail={word || onlyBets ? 'Ändra sökningen eller visa alla matcher.' : 'Nya matcher dyker upp när de är hämtade.'} />
            : groupBy(matches, (match) => dayName(match.startTime!)).map(([day, rows]) => (
              <section className="bet-day" key={day}>
                <h2>{day}</h2>
                <div className="match-leagues">
                  {groupBy(rows, (match) => match.leagueName ?? 'Övrigt').map(([league, group]) => (
                    <section className="match-league" key={league}>
                      <h3>{league}</h3>
                      <ul>{group.map((match) => <MatchLine match={match} key={match.matchKey} />)}</ul>
                    </section>
                  ))}
                </div>
              </section>
            ))}
    </div>
  );
}

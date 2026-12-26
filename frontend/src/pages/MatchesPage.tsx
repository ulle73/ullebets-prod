import { PageTitle } from '../components/PageTitle';
import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Choice } from '../components/Choice';
import { EntityLink } from '../components/EntityLink';
import { MatchLine } from '../components/MatchLine';
import { SearchField } from '../components/SearchField';
import { Skeleton } from '../components/Skeleton';
import { StateNotice } from '../components/StateNotice';
import { AddToCalendar } from '../components/AddToCalendar';
import { canRemind } from '../domain/calendar';
import { hasTeam, useMyTeams } from '../data/my-teams';
import { useSchedule } from '../data/queries';
import { dayName, groupBy } from '../domain/count-bets';
import type { ScheduledMatch } from '../domain/types';

const HOUR = 3_600_000;

export function MatchesPage() {
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState('');
  const [now] = useState(() => Date.now());
  const schedule = useSchedule();
  const played = params.get('visa') === 'spelade';
  const which = params.get('spel') ?? '';
  const mine = useMyTeams();
  const change = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  };
  const word = search.trim().toLocaleLowerCase('sv-SE');
  // A match counts as played once it has a result, or long after kickoff if the result never came.
  const isPlayed = (match: ScheduledMatch) => match.state === 'finished' || (match.startTime !== null && now - Date.parse(match.startTime) > 3 * HOUR);
  const matches = (schedule.data?.matches ?? []).filter((match) => match.startTime && isPlayed(match) === played && (which !== 'ja' || match.bets > 0) && (which !== 'mina' || hasTeam(match, mine))
    && [match.homeTeamName, match.awayTeamName, match.leagueName].some((name) => name?.toLocaleLowerCase('sv-SE').includes(word)));
  if (played) matches.reverse();
  const remind = matches.filter((match) => canRemind(match, now));

  return (
    <div className="page-stack bets-page">
      <header className="bets-header">
        <PageTitle name="Matcher" /><h1>Matcher</h1>
        <p>Matcherna vi följer. Klicka på en match för statistik, odds och våra spel.</p>
      </header>
      <div className="bet-filters">
        <Choice label="Kommande eller spelade" value={played ? 'spelade' : ''} onChange={(v) => change('visa', v)} options={[['', 'Kommande'], ['spelade', 'Spelade']]} />
        <Choice label="Vilka matcher" value={which} onChange={(v) => change('spel', v)} options={[['', 'Alla'], ['ja', 'Med våra spel'], ['mina', 'Mina lag']]} />
        <SearchField label="Sök lag eller liga" value={search} onChange={setSearch} />
      </div>
      {schedule.isLoading ? <Skeleton title="Hämtar matcherna" />
        : schedule.isError ? <StateNotice state="failed" title="Matcherna kunde inte hämtas" detail="Försök igen om en stund." />
          : which === 'mina' && !mine.length ? <StateNotice state="empty" title="Du följer inga lag än" detail="Öppna ett lag och tryck på Följ laget, så samlas lagets matcher här. Det sparas bara i den här webbläsaren." />
          : !matches.length ? <StateNotice state="empty" title="Inga matcher här" detail={word || which ? 'Ändra sökningen eller visa alla matcher.' : 'Nya matcher dyker upp när de är hämtade.'} />
            : <>{which === 'mina' && remind.length > 0 && <div className="remind-all"><AddToCalendar matches={remind} label={remind.length === 1 ? 'Lägg matchen i kalendern' : `Lägg ${remind.length} matcher i kalendern`} name="mina-lag" /><p className="habit-note">Du får en påminnelse en timme före avspark, när startelvorna brukar vara klara. Flyttas en match ändras inte kalendern av sig själv.</p></div>}
            {groupBy(matches, (match) => dayName(match.startTime!)).map(([day, rows]) => (
              <section className="bet-day" key={day}>
                <h2>{day}</h2>
                <div className="match-leagues">
                  {groupBy(rows, (match) => match.leagueName ?? 'Övrigt').map(([league, group]) => (
                    <section className="match-league" key={league}>
                      <h3><EntityLink kind="league" id={group[0]?.leagueKey}>{league}</EntityLink></h3>
                      <ul>{group.map((match) => <MatchLine match={match} key={match.matchKey} />)}</ul>
                    </section>
                  ))}
                </div>
              </section>
            ))}</>}
    </div>
  );
}

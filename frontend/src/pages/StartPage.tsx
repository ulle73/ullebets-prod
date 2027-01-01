import { useState } from 'react';
import { Link } from 'react-router-dom';
import { PageTitle } from '../components/PageTitle';
import { Skeleton } from '../components/Skeleton';
import { StartFact } from '../components/StartFact';
import { DailyCard, nextDay } from '../components/DailyBets';
import { FallingOdds } from '../components/StartPicks';
import { DailyResults, FallingResults, OlderResults } from '../components/StartResults';
import { StateNotice } from '../components/StateNotice';
import { TeamCrest } from '../components/TeamCrest';
import { isNew, useNewSince } from '../data/last-visit';
import { myNextMatches, useMyTeams } from '../data/my-teams';
import { useBet365Bets, useCountBets, useDaily, useSchedule } from '../data/queries';
import { dayName, groupBy, when, type ClosingTip, type CountSummary, type DailyBet } from '../domain/count-bets';
import { formatKickoff } from '../domain/formatters';
import { matchStage } from '../domain/match-clock';
import { matchDetailPath } from '../domain/match-route';
import type { ScheduledMatch } from '../domain/types';

const SHOWN = 5;

/** Today's matches, or the next day that has any. */
export function nextMatches(matches: ScheduledMatch[], now = new Date()): [string, ScheduledMatch[]] | undefined {
  const days = groupBy(matches.filter((match) => match.startTime), (match) => dayName(match.startTime!, now));
  return days.find(([day]) => day === 'I dag') ?? days.find(([, rows]) => Date.parse(rows[0]!.startTime!) > now.getTime());
}

function MatchRow({ match, bets, now }: { match: ScheduledMatch; bets: number; now: number }) {
  const stage = matchStage(match, now);
  const score = match.homeScore !== null && match.awayScore !== null ? `${match.homeScore}–${match.awayScore}` : null;
  return (
    <li>
      <Link className="start-match" to={matchDetailPath(match.matchKey)}>
        <span className="start-match__time">{score ?? (match.state === 'postponed' ? 'Uppskj.' : match.state === 'cancelled' ? 'Inställd' : formatKickoff(match.startTime!))}{stage && <small className={`match-stage match-stage--${stage}`}>{stage === 'live' ? 'Pågår' : 'Väntar'}</small>}</span>
        <span className="start-match__teams">
          <span><TeamCrest name={match.homeTeamName} teamKey={match.homeTeamKey} />{match.homeTeamName}</span>
          <span><TeamCrest name={match.awayTeamName} teamKey={match.awayTeamKey} />{match.awayTeamName}</span>
        </span>
        {bets > 0 && <span className="bet-badge bet-badge--played">{bets} spel</span>}
      </Link>
    </li>
  );
}

/** The number beside a match counts its bets in Dagens spel. */
function Matches({ bets }: { bets: DailyBet[] }) {
  const schedule = useSchedule();
  const [now] = useState(() => Date.now());
  const day = nextMatches(schedule.data?.matches ?? []);
  const mine = myNextMatches(schedule.data?.matches ?? [], useMyTeams(), now);
  const betsIn = (match: ScheduledMatch) => bets.filter((bet) => bet.matchKey === match.matchKey).length;
  return (
    <section className="start-card start-card--matches" aria-label="Matcher">
      {mine.length > 0 && <div className="start-mine"><header><h2>Mina lag</h2><Link to="/matcher?spel=mina">Alla deras matcher</Link></header>{groupBy(mine, (match) => dayName(match.startTime!)).map(([name, rows]) => <div key={name}><h3>{name}</h3><ul>{rows.map((match) => <MatchRow match={match} now={now} bets={betsIn(match)} key={match.matchKey} />)}</ul></div>)}</div>}
      <header><h2>{!day || day[0] === 'I dag' ? 'Matcher i dag' : `Nästa matcher: ${day[0].toLocaleLowerCase('sv-SE')}`}</h2><Link to="/matcher">Alla matcher</Link></header>
      {schedule.isLoading ? <Skeleton title="Hämtar matcherna" /> : schedule.isError ? <p>Matcherna kunde inte hämtas. Försök igen om en stund.</p>
        : !day ? <p>Inga matcher just nu.</p>
          : groupBy(day[1], (match) => match.leagueName ?? 'Övrigt').map(([league, rows]) => <div key={league}><h3>{league}</h3><ul>{rows.map((match) => <MatchRow match={match} now={now} bets={betsIn(match)} key={match.matchKey} />)}</ul></div>)}
    </section>
  );
}

/** What to play, from the one list. It stands on its own: the other card can fail without taking it along. */
function Daily() {
  const query = useDaily('pending');
  const data = query.data;
  const since = useNewSince(data?.generatedAt);
  if (!data) return <div className="start-wait">{query.isError ? <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." /> : <Skeleton title="Hämtar spelen" />}</div>;
  const open = data.bets.filter((bet) => bet.status === 'open');
  const day = nextDay(data.bets);
  const fresh = open.filter((bet) => isNew(bet.placedAt, since)).length;
  const left = open.length - Math.min(SHOWN, day?.[1].length ?? 0);
  return (
    <section className="start-card start-card--best" aria-label="Dagens spel">
      <header><h2>{!day || day[0] === 'I dag' ? 'Dagens spel' : `Nästa spel: ${day[0].toLocaleLowerCase('sv-SE')}`}</h2><Link to="/spel?visa=dagens">Hela listan</Link></header>
      <p>De bästa spelen från alla matcher, bet365 först. Att de ger vinst är inte bevisat än.</p>
      {since !== null && open.length > 0 && <p className="start-new">{fresh ? <><strong>{fresh} {fresh === 1 ? 'nytt' : 'nya'} spel</strong> sedan du var här {when(new Date(since).toISOString())}.</> : `Inga nya spel sedan du var här ${when(new Date(since).toISOString())}.`}</p>}
      {day ? day[1].slice(0, SHOWN).map((bet) => <DailyCard bet={bet} fresh={isNew(bet.placedAt, since)} key={bet.id} />) : <p className="start-empty">Inga spel just nu. Listan fylls på när nya odds har hämtats, ungefär varannan timme.</p>}
      {left > 0 && <Link className="start-more" to="/spel?visa=dagens">Visa {left} till</Link>}
    </section>
  );
}

function Falling({ tips }: { tips: ClosingTip[] }) {
  const falling = tips.filter((tip) => tip.status === 'open').sort((a, b) => Math.abs(b.move ?? 0) - Math.abs(a.move ?? 0));
  return (
    <section className="start-card start-card--falling" aria-label="Odds som väntas sjunka">
      <header><h2>Odds som väntas sjunka</h2><Link to="/spel?visa=stangning">Alla tips</Link></header>
      <p>CLV-modellens tips, störst väntad rörelse först. De ska ge bättre odds än det sista före match, men är inte vinstspel.</p>
      {falling.length ? falling.slice(0, SHOWN).map((tip) => <FallingOdds tip={tip} key={tip.id} />) : <p className="start-empty">Inga tips just nu. Ett tips kommer när vi hämtar första oddset till en ny match.</p>}
      {falling.length > SHOWN && <Link className="start-more" to="/spel?visa=stangning">Visa {falling.length - SHOWN} till</Link>}
    </section>
  );
}

export function StartPage() {
  const daily = useDaily('pending').data;
  // For the record of 218 and the tips of the CLV model, which come in the same answer.
  const older = useCountBets({ stat: null, model: 'average_218', status: 'pending', once: 1, limit: 1 }).data;
  const atBet365 = useBet365Bets({ stat: null, status: 'pending', limit: 1 }).data;
  const graded = (daily?.summary.settled ?? 0) > 0;
  return (
    <div className="page-stack bets-page start-page">
      <PageTitle name="Start" /><h1 className="sr-only">Start</h1>
      <div className="start-grid">
        <Matches bets={daily?.bets.filter((bet) => bet.status === 'open') ?? []} />
        <Daily />
        {older && <Falling tips={older.closing.tips} />}
        <StartFact />
      </div>
      {(graded || older) && <div className="start-results">{daily && graded && <DailyResults data={daily} />}{older && <><OlderResults books={[['Unibet', older.summary], ...(atBet365 ? [['bet365', atBet365.summary] as [string, CountSummary]] : [])]} first={daily !== undefined && !graded} /><FallingResults stats={older.closing.stats} /></>}</div>}
    </div>
  );
}

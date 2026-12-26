import { useState } from 'react';
import { Link } from 'react-router-dom';
import { summaryText, type RecentMatch } from '../domain/recent';
import type { MatchSummary } from '../domain/types';
import { ResultRows } from './ResultRows';
import { TeamCrest } from './TeamCrest';

const NEXT = 3;
const when = (iso: string) => new Date(iso).toLocaleString('sv-SE', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Stockholm' });

/** What the team plays next beside what it has just played. */
export function TeamMatches({ teamKey, matches, recent }: { teamKey: string; matches: MatchSummary[]; recent: RecentMatch[] }) {
  const [now] = useState(() => Date.now());
  // An old match without a stored result still counts as upcoming, so the clock decides.
  const next = matches.filter((match) => match.state === 'upcoming' && match.startTime && Date.parse(match.startTime) > now).sort((a, b) => a.startTime!.localeCompare(b.startTime!)).slice(0, NEXT);
  if (!next.length && !recent.length) return null;
  return (
    <section className="recent team-matches" aria-label="Matcher">
      <div className="recent__teams">
        {next.length > 0 && <div className="recent__team">
          <h2>Nästa matcher</h2>
          <ul className="next-matches">
            {next.map((match) => {
              const atHome = match.homeTeamKey === teamKey;
              const [key, name] = atHome ? [match.awayTeamKey, match.awayTeamName] : [match.homeTeamKey, match.homeTeamName];
              return <li key={match.matchKey}><Link to={`/matcher/${encodeURIComponent(match.matchKey)}`}><TeamCrest name={name} teamKey={key} size="xs" /><span>{name}<small>{when(match.startTime!)}, {atHome ? 'hemma' : 'borta'}</small></span></Link></li>;
            })}
          </ul>
        </div>}
        {recent.length > 0 && <div className="recent__team">
          <h2>Senaste matcherna</h2>
          <p>{summaryText(recent)}</p>
          <ResultRows matches={recent} />
        </div>}
      </div>
      {recent.length > 0 && <p className="habit-note">Lagets egna mål står först. <strong>Chanser</strong> är hur många mål lagens avslut brukar ge. Fler mål än så brukar inte hålla i sig.</p>}
    </section>
  );
}

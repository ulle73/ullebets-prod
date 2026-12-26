import { GoalShares } from '../../components/GoalShares';
import { ResultRows } from '../../components/ResultRows';
import { summaryText, type MatchContext, type RecentMatch } from '../../domain/recent';

function Team({ name, matches }: { name: string; matches: RecentMatch[] }) {
  return (
    <div className="recent__team">
      <h3>{name}</h3>
      <p>{summaryText(matches)}</p>
      <ResultRows matches={matches} />
    </div>
  );
}

/** The last results of both teams, with what the chances were worth beside the score. */
export function RecentMatches({ context, homeName, awayName }: { context: MatchContext; homeName: string; awayName: string }) {
  const { goals } = context;
  const shares = goals ? [{ name: homeName, tone: 'home' as const, goals: goals.home }, { name: awayName, tone: 'away' as const, goals: goals.away }].flatMap((team) => (team.goals ? [{ ...team, goals: team.goals }] : [])) : [];
  return (
    <>
    <section id="form" className="analytics-panel recent" aria-label="Senaste matcherna">
      <header className="analytics-section-title"><h2>Senaste matcherna</h2></header>
      <div className="recent__teams">
        {context.home.length > 0 && <Team name={homeName} matches={context.home} />}
        {context.away.length > 0 && <Team name={awayName} matches={context.away} />}
        {context.meetings.length > 0 && <div className="recent__team recent__team--meetings"><h3>Inbördes möten</h3><p>Sett från {homeName}. Så få matcher säger lite om nästa.</p><ResultRows matches={context.meetings} year /></div>}
      </div>
      <p className="habit-note">Lagets egna mål står först. <strong>Chanser</strong> är hur många mål lagens avslut brukar ge. Fler mål än så brukar inte hålla i sig.</p>
    </section>
    {goals && shares.length > 0 && <section className="analytics-panel" aria-label="Mål i matcherna">
      <header className="analytics-section-title"><h2>Mål i matcherna</h2></header>
      <GoalShares teams={shares} league={goals.league} />
    </section>}
    </>
  );
}

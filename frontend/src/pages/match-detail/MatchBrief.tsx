import { TeamKeys } from '../../components/habits/TeamKeys';
import { count } from '../../domain/count-bets';
import type { TeamHabits } from '../../domain/habits';
import { lineupNote, type Lineup } from '../../domain/lineup';
import { matchBrief, strengthFromOdds, type Strength } from '../../domain/match-brief';
import type { MarketResult } from '../../domain/other-books';
import { one } from '../../domain/recent';
import { MarketView } from './MarketView';

const STRENGTH: Record<Strength, (home: string, away: string) => string> = {
  home: (home) => `${home} är klar favorit`,
  away: (_, away) => `${away} är klar favorit`,
  'slight-home': (home) => `${home} är favorit`,
  'slight-away': (_, away) => `${away} är favorit`,
  even: () => 'En jämn match',
};

/** The match in a few seconds: who is stronger, what each team stands out for and who shoots. */
export function MatchBrief({ home, away, homeName, awayName, lineup, result }: { home: TeamHabits | undefined; away: TeamHabits | undefined; homeName: string; awayName: string; lineup: Lineup | null | undefined; result?: MarketResult | null | undefined }) {
  const view = matchBrief(home, away);
  if (!view) return null;
  const { goals, teams, count: unusual } = view;
  const strength = result ? strengthFromOdds(result) : goals?.strength;
  const side = (value: Strength | undefined) => value?.replace('slight-', '');
  return (
    <section id="korthet" className="analytics-panel match-brief" aria-label="Matchen i korthet">
      <header className="analytics-section-title"><h2>Matchen i korthet</h2></header>
      {goals && (
        <div className="match-brief__goals">
          <p>{STRENGTH[strength ?? goals.strength](homeName, awayName)}</p>
          <dl>
            <div><dt className="sr-only">Väntade mål {homeName}</dt><dd>{one(goals.home)}</dd></div>
            <div className="match-brief__bar" aria-hidden="true"><i style={{ flexGrow: goals.home }} /><i style={{ flexGrow: goals.away }} /></div>
            <div><dt className="sr-only">Väntade mål {awayName}</dt><dd>{one(goals.away)}</dd></div>
          </dl>
          <small>Väntade mål, från lagens tidigare mål och chanser{side(strength) !== side(goals.strength) && '. Oddsen ser matchen annorlunda, och rubriken följer oddsen.'}</small>
        </div>
      )}
      {result && <MarketView result={result} homeName={homeName} awayName={awayName} />}
      <div className="match-brief__teams">
        {([['home', homeName], ['away', awayName]] as const).map(([side, name]) => {
          const { findings, shooter } = teams[side];
          const { note, out } = shooter ? lineupNote(lineup?.[side], lineup?.confirmed ?? false, shooter.playerId) : {};
          return (
            <div key={side}>
              <h3><span className={`team-dot team-dot--${side}`}>{name}</span></h3>
              {findings.length ? <TeamKeys findings={findings} /> : <p className="habit-note">Hör inte till det mesta eller minsta i ligan i något vi mäter.</p>}
              {shooter && (
                <ul className={`habit-keys match-brief__shooter${out ? ' is-out' : ''}`}>
                  <li><strong>{count(shooter.shots / shooter.matches)}</strong><span><b>{shooter.name}</b> skjuter mest i laget<small>Skott per match{note ? ` · ${note}` : ''}</small></span></li>
                </ul>
              )}
            </div>
          );
        })}
      </div>
      {unusual && <p className="match-brief__count"><b>{unusual.name}:</b> {unusual.value > unusual.league ? 'fler' : 'färre'} än vanligt väntas, {count(unusual.value)} mot ligans {count(unusual.league)}.</p>}
    </section>
  );
}

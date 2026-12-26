import { useState } from 'react';
import { Link } from 'react-router-dom';
import { count } from '../../domain/count-bets';
import { fairOdds, share } from '../../domain/habits';
import { nextGoalPath } from '../../domain/leads';
import { resultChance, TESTED } from '../../domain/live-goals';
import { chanceOver, LAST_MINUTE, shotsLeft } from '../../domain/live-shots';

export interface LiveTeam { name: string; tone: 'home' | 'away'; before: number; }

const whole = (value: string, most: number) => Math.max(0, Math.min(most, Math.round(Number(value) || 0)));

/** Type in the clock, the score and the shots: get the final count, the chance and the break-even odds. */
export function LiveShots({ teams, goalsBefore, minuteByClock }: { teams: [LiveTeam, LiveTeam]; goalsBefore: [number, number] | null; minuteByClock: number | null }) {
  const [minute, setMinute] = useState(minuteByClock === null ? 60 : Math.min(LAST_MINUTE, 5 * Math.round(minuteByClock / 5)));
  const [goals, setGoals] = useState<[number, number]>([0, 0]);
  const [typed, setTyped] = useState<[number | null, number | null]>([null, null]);
  const [lines, setLines] = useState<[number | null, number | null]>([null, null]);
  const change = <T,>(pair: [T, T], index: number, value: T): [T, T] => (index === 0 ? [value, pair[1]] : [pair[0], value]);

  const tested = minute >= TESTED.from && minute <= TESTED.to;
  const result = goalsBefore && tested ? resultChance({ before: goalsBefore, minute, goals }) : null;

  return (
    <section id="live" className="analytics-panel live-shots" aria-label="Räkna live">
      <header className="analytics-section-title"><h2>Räkna live</h2><span>{goalsBefore ? 'Skott och resultat' : 'Lagens skott'}</span></header>
      <div className="live-shots__clock">
        <label htmlFor="live-minute">Minut <strong>{minute}</strong></label>
        <input id="live-minute" type="range" min={0} max={LAST_MINUTE} step={5} value={minute} onChange={(event) => setMinute(Number(event.target.value))} />
      </div>
      {minuteByClock !== null && <p className="habit-note live-shots__note">Matchen pågår. Minuten är uppskattad från avsparkstiden och målen hämtas inte, så fyll i minut och ställning själv.</p>}
      <div className="live-shots__teams">
        {teams.map((team, index) => {
          // Until the user types a count, assume the team has shot as forecast.
          const soFar = typed[index] ?? Math.round(team.before - shotsLeft({ before: team.before, minute, lead: 0, soFar: team.before }) / 1.02);
          const shots = Math.max(0, soFar);
          const left = shotsLeft({ before: team.before, minute, lead: goals[index]! - goals[1 - index]!, soFar: shots });
          const line = lines[index] ?? Math.floor(shots + left) + 0.5;
          const over = chanceOver(left, shots, line);
          return (
            <div key={team.tone}>
              <h3><span className={`team-dot team-dot--${team.tone}`}>{team.name}</span></h3>
              <div className="live-shots__inputs">
                <label>Mål<input type="number" inputMode="numeric" min={0} max={9} value={goals[index]} onChange={(event) => setGoals(change(goals, index, whole(event.target.value, 9)))} /></label>
                <label>Skott hittills<input type="number" inputMode="numeric" min={0} max={40} value={shots} onChange={(event) => setTyped(change(typed, index, whole(event.target.value, 40)))} /></label>
                <label>Lina<input type="number" inputMode="decimal" min={0.5} max={49.5} step={1} value={line} onChange={(event) => setLines(change(lines, index, whole(String(Number(event.target.value) - 0.5), 49) + 0.5))} /></label>
              </div>
              <dl>
                <div><dt>Väntat slutantal</dt><dd>{count(shots + left)}</dd></div>
                <div><dt>Över {line.toLocaleString('sv-SE')}</dt><dd>{share(over)}<small>rättvist odds {fairOdds(over)}</small></dd></div>
                <div><dt>Under {line.toLocaleString('sv-SE')}</dt><dd>{share(1 - over)}<small>rättvist odds {fairOdds(1 - over)}</small></dd></div>
              </dl>
            </div>
          );
        })}
      </div>
      {goalsBefore && !result && (
        <div className="live-shots__result">
          <h3>Så slutar matchen</h3>
          <p className="habit-note">Visas mellan minut {TESTED.from} och {TESTED.to}. Utanför det har räkningen inte klarat vårt test eller inte testats.</p>
        </div>
      )}
      {result && (
        <div className="live-shots__result">
          <h3>Så slutar matchen</h3>
          <dl>
            {([[teams[0].name, result.home], ['Oavgjort', result.draw], [teams[1].name, result.away]] as const).map(([name, chance]) => (
              <div key={name}><dt>{name}</dt><dd>{share(chance)}<small>rättvist odds {fairOdds(chance)}</small></dd></div>
            ))}
          </dl>
          <p className="habit-note">Räknas på minuten, ställningen och lagens tidigare mål och xG. Skotten hittills påverkar inte. Testat i minut 15 till 75 på 558 matcher som inte användes för att ställa in räkningen: chanserna stämde på högst 5 procentenheter när, så 40 % kan i verkligheten vara 35 till 45. Vi har inte testat den mot liveodds. Gäller inte efter rött kort.</p>
          <p className="habit-note"><Link to={nextGoalPath(minute)}>Vem gör nästa mål?</Link> Se hur det har gått för alla lag från samma ställning. <Link to="/statistik?visa=ledningar&fraga=tryck">Ger tryck mål?</Link> Nej, inte fler än väntat.</p>
        </div>
      )}
      <p className="habit-note"><strong>Skotten:</strong> Lag som ligger under med ett mål skjuter i snitt 23 % mer resten av matchen, lag som leder 13 % mindre. Testat på 305 matcher som inte användes för att ställa in räkningen: den träffade bättre än prognosen före match. Vi har inte testat den mot liveodds.</p>
      <p className="habit-note"><strong>Efter rött kort stämmer den inte.</strong> I 121 matcher sköt laget med tio man i snitt 29 % färre skott resten av matchen än räknaren sa, och motståndaren 45 % fler. Vi har provat att räkna in kortet, men det klarade inte vårt test.</p>
    </section>
  );
}

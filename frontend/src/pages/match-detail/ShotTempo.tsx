import type { CSSProperties, ReactNode } from 'react';
import type { ShotTempoState as TempoView } from './view-model';

function number(value: number | null): string {
  return value === null ? '—' : value.toLocaleString('sv-SE', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
}

function percent(value: number | null): string {
  if (value === null) return '—';
  const whole = Math.round(value);
  return `${whole > 0 ? '+' : whole < 0 ? '−' : ''}${Math.abs(whole)} %`;
}

function TempoBar({ label, view, tone }: { label: string; view: TempoView['home']; tone: 'home' | 'away' }) {
  const style = {
    '--tempo-value': `${(view.ratio ?? 0) * 100}%`,
    '--tempo-league': `${(view.leagueRatio ?? 0) * 100}%`,
  } as CSSProperties;
  return (
    <div className={`tempo-row tempo-row--${tone}`}>
      <span>{label}</span>
      <strong>{number(view.value)}</strong>
      <span className="tempo-bar" style={style} aria-hidden="true"><i />{view.leagueRatio !== null ? <b /> : null}</span>
      <em>{view.forecast && view.deltaPercent === null ? '' : percent(view.deltaPercent)}</em>
      {view.soFar !== null && <small>hittills {number(view.soFar)}</small>}
    </div>
  );
}

/**
 * How much a shot is worth in each state against the teams' own average, penalties left out. All teams together, 1,138 matches without a
 * red card, measured 2026-12-26 with scripts/offline_v2/measure_state_quality.py.
 */
const SHOT_WORTH = [['I underläge', '−10 %'], ['Lika', '−3 %'], ['I ledning', '+14 %']] as const;

function ShotWorth() {
  return (
    <div className="shot-worth" role="group" aria-label="Hur bra skotten är">
      <h3>Hur bra är skotten?</h3>
      <dl>{SHOT_WORTH.map(([state, worth]) => <div key={state}><dt>{state}</dt><dd>{worth}</dd></div>)}</dl>
      <p>Så mycket mer eller mindre är ett skott värt i xG än lagen brukar. Ett lag i underläge skjuter mer men sämre, och tillsammans ger det bara omkring 4 % mer xG, vilket kan vara slump. Gäller alla lag tillsammans, inte just de här två.</p>
    </div>
  );
}

interface Teams { homeName: string; awayName: string; homeLabel: string; awayLabel: string; }

/** Both teams' numbers when the home team leads, when it is level and when the away team leads. */
function StatePanel({ id, title, unit, name, when = '', states, teams, note, children }: { id?: string | undefined; title: string; unit: string; name: string; when?: string; states: TempoView[]; teams: Teams; note: string; children?: ReactNode }) {
  const labels = { home: `${teams.homeName} leder${when}`, tied: `Det står lika${when}`, away: `${teams.awayName} leder${when}` };
  return (
    <section id={id} className="analytics-panel tempo-panel" aria-label={title}>
      <header className="analytics-section-title"><h2>{title}</h2><span>{unit}</span></header>
      <div className="tempo-grid">
        {states.map((state) => (
          <figure className="tempo-state" aria-label={`${name} ${labels[state.key]}`} key={state.key}>
            <figcaption><strong>{labels[state.key]}</strong></figcaption>
            <TempoBar label={teams.homeLabel} view={state.home} tone="home" />
            <TempoBar label={teams.awayLabel} view={state.away} tone="away" />
          </figure>
        ))}
      </div>
      <p className="habit-note">{note}</p>
      {children}
    </section>
  );
}

export function ShotTempo({ id, states, ...teams }: { id?: string | undefined; states: TempoView[] } & Teams) {
  const forecast = states.some((state) => state.home.forecast || state.away.forecast);
  return (
    <StatePanel id={id} title="Skott beroende på ställningen" unit="Per 30 minuter" name="Skottempo" states={states} teams={teams} note={forecast
      ? 'Stora siffran är vad du kan vänta dig: lagets skottnivå, hur mycket motståndaren släpper till och hur ligan brukar ändra sig vid ställningen. I vårt test på senare matcher träffade den bättre än lagets egen siffra, ”hittills”, som bygger på få minuter. Procenten är jämfört med när det står lika. Strecket är ligans snitt.'
      : 'Strecket är ligans snitt. Att lag i underläge skjuter mer stämmer för ligan som helhet. Hur mycket just ett lag avviker bygger på få minuter och har inte visat sig hålla från match till match.'}><ShotWorth /></StatePanel>
  );
}

export function HalfTimeCorners({ states, ...teams }: { states: TempoView[] } & Teams) {
  return (
    <StatePanel id="stallning" title="Hörnor i andra halvlek" unit="Väntat antal" name="Hörnor när" when=" i paus" states={states} teams={teams}
      note="Räknat vid ett måls ledning. Lag som ligger under i paus tar fler hörnor efter vilan och lag som leder färre, det höll på 578 senare matcher. För matchens totala antal gav ställningen ingen hjälp, så det här säger något om lagens hörnor, inte om matchens. Inte testat mot liveodds. Gäller inte efter rött kort." />
  );
}

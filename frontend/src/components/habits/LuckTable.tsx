import { count } from '../../domain/count-bets';
import { CLEAR_LUCK, type GoalLuck } from '../../domain/habits';
import { EntityLink } from '../EntityLink';
import { TeamCrest } from '../TeamCrest';
import type { HabitSide } from './HabitTable';

export interface LuckRow { teamKey: string; teamName: string | null; luck: GoalLuck; }
export type LuckView = 'for' | 'against';

const pair = (luck: GoalLuck, view: LuckView) => (view === 'for' ? { goals: luck.goals, chances: luck.xg } : { goals: luck.against, chances: luck.xgAgainst });
export const gap = (luck: GoalLuck, view: LuckView) => pair(luck, view).goals - pair(luck, view).chances;
const signed = (value: number) => `${value > 0 ? '+' : value < 0 ? '−' : ''}${count(Math.abs(value))}`;

function Cells({ luck, view }: { luck: GoalLuck; view: LuckView }) {
  const { goals, chances } = pair(luck, view);
  return <><td>{goals}</td><td>{count(chances)}</td><td><strong>{signed(goals - chances)}</strong></td></>;
}

/** The teams whose goals lie far from their chances, one list for each direction. */
export function LuckLists({ rows, view }: { rows: LuckRow[]; view: LuckView }) {
  const titles = view === 'for' ? ['Fler mål än chanserna', 'Färre mål än chanserna'] : ['Fler insläppta än chanserna', 'Färre insläppta än chanserna'];
  return (
    <div className="form-tables luck-lists">
      {titles.map((title, index) => {
        const way = index ? -1 : 1;
        const found = rows.filter((row) => way * gap(row.luck, view) >= CLEAR_LUCK).sort((a, b) => way * (gap(b.luck, view) - gap(a.luck, view)));
        return (
          <section className="bet-table" key={title} aria-label={title}>
            <h2>{title}</h2>
            {found.length ? <table>
              <thead><tr><th scope="col">Lag</th><th scope="col">Mål</th><th scope="col">xG</th><th scope="col">Skillnad</th></tr></thead>
              <tbody>{found.map((row) => <tr key={row.teamKey}><th scope="row"><EntityLink kind="team" id={row.teamKey} className="habit-grid__team"><TeamCrest name={row.teamName} teamKey={row.teamKey} size="xs" />{row.teamName}</EntityLink></th><Cells luck={row.luck} view={view} /></tr>)}</tbody>
            </table> : <p className="habit-note">Inget lag sticker ut just nu.</p>}
          </section>
        );
      })}
    </div>
  );
}

/** Both teams of a match, goals beside chances. */
export function LuckTable({ sides }: { sides: HabitSide[] }) {
  return (
    <div className="form-tables">
      {sides.map((side) => side.habits.luck && (
        <div className="bet-table" key={side.tone}>
          <table>
            <thead><tr><th scope="col"><span className={`team-dot team-dot--${side.tone}`}>{side.name}</span></th><th scope="col">Mål</th><th scope="col">xG</th><th scope="col">Skillnad</th></tr></thead>
            <tbody>{([['for', 'Gjorda'], ['against', 'Insläppta']] as const).map(([view, name]) => <tr key={view}><th scope="row">{name}</th><Cells luck={side.habits.luck!} view={view} /></tr>)}</tbody>
          </table>
        </div>
      ))}
    </div>
  );
}

export function LuckNote() {
  return <p className="habit-note">Lagens senaste 10 matcher. xG är hur många mål chanserna brukar ge. Skillnaden är mest tur: i vårt test på 1&nbsp;232 lagmatcher var den i snitt borta i nästa match, både för gjorda och insläppta mål. Lita därför mer på xG än på målen. Vi har inte testat det mot oddsen.</p>;
}

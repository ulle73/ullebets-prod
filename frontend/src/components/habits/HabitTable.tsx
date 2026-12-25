import type { CSSProperties } from 'react';
import { groupKeys, TRAITS, traitValue, type TeamHabits, type Trait, type TraitGroup } from '../../domain/habits';

export interface HabitSide { name: string; tone: 'home' | 'away'; habits: TeamHabits; }

const place = (trait: Trait) => (trait.rank && trait.teams ? `${trait.rank} av ${trait.teams}` : 'inte rankat');

/** One row per habit: each team's place among the league's teams, with its own number beside it. */
export function HabitTable({ sides, group }: { sides: HabitSide[]; group: TraitGroup }) {
  const rows = groupKeys(group).filter((key) => sides.some((side) => side.habits.traits[key]));
  return (
    <div className="bet-table bet-table--stack habit-table">
      <table>
        <thead><tr><th scope="col">Vana</th><th scope="col">Plats i ligan, lägst till högst</th>{sides.map((side) => <th scope="col" key={side.tone}><span className={`team-dot team-dot--${side.tone}`}>{side.name}</span></th>)}<th scope="col">Ligan</th></tr></thead>
        <tbody>
          {rows.map((key) => (
            <tr key={key}>
              <th scope="row">{TRAITS[key].label}</th>
              <td className="habit-table__track">
                <span className="habit-track" aria-hidden="true">
                  {sides.map((side) => {
                    const trait = side.habits.traits[key];
                    if (!trait?.rank || !trait.teams) return null;
                    const at = trait.teams > 1 ? ((trait.teams - trait.rank) / (trait.teams - 1)) * 100 : 50;
                    return <i key={side.tone} className={`habit-track__dot habit-track__dot--${side.tone}${trait.clear ? ' is-clear' : ''}`} style={{ '--at': `${at}%` } as CSSProperties} />;
                  })}
                </span>
              </td>
              {sides.map((side) => {
                const trait = side.habits.traits[key];
                return <td key={side.tone} data-label={side.name} className={trait?.clear ? 'is-clear' : undefined}>{trait ? <>{traitValue(key, trait.value)}<small>{place(trait)}</small></> : '—'}</td>;
              })}
              <td data-label="Ligan" className="habit-table__league">{traitValue(key, sides.find((side) => side.habits.traits[key])!.habits.traits[key]!.leagueAverage)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

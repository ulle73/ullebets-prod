import { percent, count } from '../../domain/count-bets';
import { FORM_NAMES, type FormStat } from '../../domain/habits';
import type { HabitSide } from './HabitTable';

/** The last five matches beside what an average team gets against the same opponents. */
export function FormTable({ sides }: { sides: HabitSide[] }) {
  return (
    <div className="form-tables">
      {sides.filter((side) => Object.keys(side.habits.form).length > 0).map((side) => (
        <div className="bet-table" key={side.tone}>
          <table>
            <thead><tr><th scope="col">{sides.length > 1 ? <span className={`team-dot team-dot--${side.tone}`}>{side.name}</span> : 'Per match'}</th><th scope="col">Senaste 5</th><th scope="col">Normalt mot dem</th><th scope="col">Skillnad</th></tr></thead>
            <tbody>
              {(Object.keys(FORM_NAMES) as FormStat[]).map((stat) => {
                const form = side.habits.form[stat];
                return form ? <tr key={stat}><th scope="row">{FORM_NAMES[stat]}</th><td>{count(form.average)}</td><td>{count(form.opponentNormal)}</td><td><strong>{percent(form.average / form.opponentNormal - 1)}</strong></td></tr> : null;
              })}
            </tbody>
          </table>
        </div>
      ))}
    </div>
  );
}

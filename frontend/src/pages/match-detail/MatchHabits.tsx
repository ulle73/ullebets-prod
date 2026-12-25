import { useState } from 'react';
import { FormTable } from '../../components/habits/FormTable';
import { HabitTable, type HabitSide } from '../../components/habits/HabitTable';
import { ShooterChoice, ShooterNote, ShooterTable, useShooterChoice } from '../../components/habits/ShooterTable';
import { TeamKeys } from '../../components/habits/TeamKeys';
import { findings } from '../../domain/habits';

/** What stands out, all habits side by side, form against the opponents met, and who shoots. */
export function MatchHabits({ sides }: { sides: HabitSide[] }) {
  const choice = useShooterChoice();
  const [all, setAll] = useState(false);
  // The strongest of each team first, so one team cannot fill the list.
  const perTeam = sides.map((side) => findings(side.name, side.habits));
  const keys = Array.from({ length: 3 }, (_, index) => perTeam.flatMap((rows) => rows.slice(index, index + 1))).flat();
  return (
    <>
      <section className="analytics-panel" aria-label="Det här sticker ut">
        <header className="analytics-section-title"><h2>Det här sticker ut</h2></header>
        {keys.length ? <TeamKeys findings={keys} showTeam /> : <p className="habit-note">Inget av lagen skiljer sig tydligt från ligan i det vi mäter.</p>}
      </section>
      <section className="analytics-panel" aria-label="Lagens vanor">
        <header className="analytics-section-title"><h2>Lagens vanor</h2><span>Hemma och borta ihop</span></header>
        <HabitTable sides={sides} />
        <p className="habit-note">Fylld prick och fet siffra: tydligt annorlunda än ligan. Annars kan det vara slump. Vi visar bara vanor som brukar hålla i sig från match till match.</p>
      </section>
      <section className="analytics-panel" aria-label="Form mot motståndet">
        <header className="analytics-section-title"><h2>Form mot motståndet</h2><span>Senaste 5 matcherna</span></header>
        <FormTable sides={sides} />
        <p className="habit-note">”Normalt mot dem” är vad ett genomsnittligt lag får mot samma fem motståndare. Då syns om formen är lagets egen eller bara lätta matcher.</p>
      </section>
      <section className="analytics-panel" aria-label="Skyttar">
        <header className="analytics-section-title"><h2>Skyttar</h2><ShooterChoice {...choice} /></header>
        <div className="shooter-tables">
          {sides.map((side) => <ShooterTable key={side.tone} title={side.name} tone={side.tone} view={choice.view} line={choice.line} most={all ? undefined : 5} rows={side.habits.shooters.map((shooter) => ({ shooter }))} />)}
        </div>
        {!all && sides.some((side) => side.habits.shooters.length > 5) && <button type="button" className="builder-more" onClick={() => setAll(true)}>Visa alla skyttar</button>}
        <ShooterNote line={choice.line} />
      </section>
    </>
  );
}

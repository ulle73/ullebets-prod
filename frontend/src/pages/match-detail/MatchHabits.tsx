import { clearFavourite } from '../../domain/favourites';
import { useState } from 'react';
import { BookedNote, BookedTable } from '../../components/habits/BookedTable';
import { ExpectedCounts } from '../../components/habits/ExpectedCounts';
import { FormTable } from '../../components/habits/FormTable';
import { HabitTable, type HabitSide } from '../../components/habits/HabitTable';
import { LuckNote, LuckTable } from '../../components/habits/LuckTable';
import { MeetingNote, PlayerCountChoice, PlayerCountNote, PlayerCountTable, usePlayerCountChoice } from '../../components/habits/PlayerCountTable';
import { SetTakers } from '../../components/habits/SetTakers';
import { MissingShots, ShooterChoice, ShooterNote, ShooterTable, useShooterChoice } from '../../components/habits/ShooterTable';
import { TeamKeys } from '../../components/habits/TeamKeys';
import { Choice } from '../../components/Choice';
import { expectedCounts, findings, groupsIn, type TraitGroup } from '../../domain/habits';
import { lineupNote, type Lineup } from '../../domain/lineup';
import { hasMeeting, MEETING_LINES, meetingChance } from '../../domain/player-meeting';

/** What stands out, all habits side by side, form against the opponents met, and who shoots. */
export function MatchHabits({ sides, lineup, played = false }: { sides: HabitSide[]; lineup?: Lineup | null | undefined; played?: boolean }) {
  const choice = useShooterChoice();
  // The line that has a chance for this very match comes first.
  const counted = usePlayerCountChoice(played ? 0.5 : MEETING_LINES.fouls);
  const [all, setAll] = useState(false);
  const [group, setGroup] = useState<TraitGroup>('shots');
  const [home, away] = (['home', 'away'] as const).map((tone) => sides.find((side) => side.tone === tone));
  const meeting = !played && hasMeeting(counted.stat) && counted.line === MEETING_LINES[counted.stat] ? counted.stat : null;
  const groups = groupsIn(sides.map((side) => side.habits));
  // The strongest of each team first, so one team cannot fill the list.
  const perTeam = sides.map((side) => findings(side.name, side.habits));
  const keys = Array.from({ length: 3 }, (_, index) => perTeam.flatMap((rows) => rows.slice(index, index + 1))).flat();
  return (
    <>
      {/* Before the match this is said at the top of the page (MatchBrief). */}
      {played && <section id="lagen" className="analytics-panel" aria-label="Det här sticker ut">
        <header className="analytics-section-title"><h2>Det här sticker ut</h2></header>
        {keys.length ? <TeamKeys findings={keys} showTeam /> : <p className="habit-note">Inget av lagen skiljer sig tydligt från ligan i det vi mäter.</p>}
      </section>}
      {/* After the match the habits already contain its result, so it is no longer a forecast. */}
      {!played && <ExpectedCounts rows={expectedCounts(home?.habits, away?.habits)} homeName={home?.name ?? ''} awayName={away?.name ?? ''} favourite={{ home: home?.name, away: away?.name, none: undefined }[clearFavourite(home?.habits.goals, away?.habits.goals)?.side ?? 'none']} />}
      <section id={played ? undefined : 'lagen'} className="analytics-panel" aria-label="Lagens vanor">
        <header className="analytics-section-title"><h2>Lagens vanor</h2>{groups.length > 1 ? <Choice label="Vilka vanor" value={group} onChange={setGroup} options={groups} /> : <span>Hemma och borta ihop</span>}</header>
        {group === 'style' && <MissingShots teams={sides} />}
        <HabitTable sides={sides} group={group} />
        <p className="habit-note">Fylld prick och fet siffra: tydligt annorlunda än ligan. Annars kan det vara slump. Hemma och borta ihop. Vi visar bara vanor som brukar hålla i sig från match till match.</p>
      </section>
      <section className="analytics-panel" aria-label="Form mot motståndet">
        <header className="analytics-section-title"><h2>Form mot motståndet</h2><span>Senaste 5 matcherna</span></header>
        <FormTable sides={sides} />
        <p className="habit-note">”Normalt mot dem” är vad ett genomsnittligt lag får mot samma fem motståndare. Då syns om formen är lagets egen eller bara lätta matcher.</p>
      </section>
      {sides.some((side) => side.habits.luck) && <section className="analytics-panel" aria-label="Mål och chanser">
        <header className="analytics-section-title"><h2>Mål och chanser</h2><span>Senaste 10 matcherna</span></header>
        <LuckTable sides={sides} />
        <LuckNote />
      </section>}
      {sides.some((side) => side.habits.shooters.length) && <section id="skyttar" className="analytics-panel" aria-label="Skyttar">
        <header className="analytics-section-title"><h2>Skyttar</h2><ShooterChoice {...choice} /></header>
        <MissingShots shooters teams={sides} />
        <div className="shooter-tables">
          {sides.filter((side) => side.habits.shooters.length).map((side) => <ShooterTable key={side.tone} title={side.name} tone={side.tone} view={choice.view} line={choice.line} most={all ? undefined : 5} rows={side.habits.shooters.map((shooter) => ({ shooter, ...lineupNote(lineup?.[side.tone], lineup?.confirmed ?? false, shooter.playerId) }))} />)}
        </div>
        {!all && sides.some((side) => side.habits.shooters.length > 5) && <button type="button" className="builder-more" onClick={() => setAll(true)}>Visa alla skyttar</button>}
        <ShooterNote line={choice.line} view={choice.view} shooters={sides.flatMap((side) => side.habits.shooters)}
          bench={sides.some((side) => side.habits.shooters.some((shooter) => lineup?.[side.tone]?.bench.some((player) => player.playerId === shooter.playerId)))} />
        <SetTakers sides={sides.map((side) => ({ ...side, lineup: lineup?.[side.tone] }))} confirmed={lineup?.confirmed ?? false} />
      </section>}
      {sides.some((side) => side.habits.booked?.length) && <section id="kort" className="analytics-panel" aria-label="Får kort oftare än andra">
        <header className="analytics-section-title"><h2>Får kort oftare än andra</h2></header>
        <div className="shooter-tables">
          {sides.map((side) => <BookedTable key={side.tone} title={side.name} tone={side.tone} most={5} rows={(side.habits.booked ?? []).map((player) => ({ player, ...lineupNote(lineup?.[side.tone], lineup?.confirmed ?? false, player.playerId) }))} />)}
        </div>
        <BookedNote />
      </section>}
      {sides.some((side) => side.habits.players?.length) && <section id="fouls" className="analytics-panel" aria-label="Fouls, tacklingar och passningar">
        <header className="analytics-section-title"><h2>Fouls, tacklingar och passningar</h2><PlayerCountChoice {...counted} players={sides.flatMap((side) => side.habits.players ?? [])} /></header>
        <div className="shooter-tables">
          {sides.filter((side) => side.habits.players?.length).map((side) => <PlayerCountTable key={side.tone} title={side.name} tone={side.tone} stat={counted.stat} line={counted.line} most={5} rows={side.habits.players!.map((player) => ({ player, chance: meeting && meetingChance(player, meeting, side.tone, (side.tone === 'home' ? away : home)?.habits), ...lineupNote(lineup?.[side.tone], lineup?.confirmed ?? false, player.playerId) }))} />)}
        </div>
        {meeting && home && away && <MeetingNote stat={meeting} />}
        <PlayerCountNote stat={counted.stat} />
      </section>}
    </>
  );
}

import type { TeamHabits } from '../../domain/habits';
import { lineupNote, type LineupTeam } from '../../domain/lineup';

/** Who shoots the team's free kicks and who has taken its penalties. */
export function SetTakers({ sides, confirmed = false }: { sides: { name: string; tone: 'home' | 'away'; habits: TeamHabits; lineup?: LineupTeam | undefined }[]; confirmed?: boolean }) {
  const player = (lineup: LineupTeam | undefined, id: number, name: string, record: string) => {
    const { note, out } = lineupNote(lineup, confirmed, id);
    return <><strong className={out ? 'is-out' : undefined}>{name}</strong><span>{record}{note && ` · ${note}`}</span></>;
  };
  const known = sides.flatMap(({ habits: { takers }, ...side }) => (takers ? [{ ...side, takers }] : []));
  if (!known.length) return null;
  return (
    <div className="set-takers">
      <h3>Frisparkar och straffar</h3>
      <div>
        {known.map(({ name, tone, takers, lineup }) => (
          <dl key={tone}>
            {sides.length > 1 && <div className="set-takers__team"><dt className={`team-dot team-dot--${tone}`}>{name}</dt></div>}
            {takers.freeKicks && <div><dt>Flest frisparkar</dt><dd>{player(lineup, takers.freeKicks.playerId, takers.freeKicks.name, `${takers.freeKicks.taken} av lagets senaste ${takers.freeKicks.of}`)}</dd></div>}
            {takers.penalties.length > 0 && <div><dt>Har slagit straff</dt><dd>{takers.penalties.map((row) => <p key={row.playerId}>{player(lineup, row.playerId, row.name, `${row.scored} mål på ${row.taken}`)}</p>)}</dd></div>}
          </dl>
        ))}
      </div>
      <p className="habit-note">Frisparkar som skjuts direkt mot mål. Den som har slagit flest slår nästa i ungefär varannan. Straffar är svårare att gissa: den som slog lagets förra slog nästa i 46 % av fallen. Vi visar de fem senaste, senaste skytten först.</p>
    </div>
  );
}

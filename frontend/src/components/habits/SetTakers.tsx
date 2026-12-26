import type { TeamHabits } from '../../domain/habits';

/** Who shoots the team's free kicks and who has taken its penalties. */
export function SetTakers({ sides }: { sides: { name: string; tone: 'home' | 'away'; habits: TeamHabits }[] }) {
  const known = sides.flatMap(({ habits: { takers }, ...side }) => (takers ? [{ ...side, takers }] : []));
  if (!known.length) return null;
  return (
    <div className="set-takers">
      <h3>Frisparkar och straffar</h3>
      <div>
        {known.map(({ name, tone, takers }) => (
          <dl key={tone}>
            {sides.length > 1 && <div className="set-takers__team"><dt className={`team-dot team-dot--${tone}`}>{name}</dt></div>}
            {takers.freeKicks && <div><dt>Flest frisparkar</dt><dd><strong>{takers.freeKicks.name}</strong><span>{takers.freeKicks.taken} av lagets senaste {takers.freeKicks.of}</span></dd></div>}
            {takers.penalties.length > 0 && <div><dt>Har slagit straff</dt><dd>{takers.penalties.map((player) => <p key={player.playerId}><strong>{player.name}</strong><span>{player.scored} mål på {player.taken}</span></p>)}</dd></div>}
          </dl>
        ))}
      </div>
      <p className="habit-note">Frisparkar som skjuts direkt mot mål. Den som har slagit flest slår nästa i ungefär varannan. Straffar är svårare att gissa: den som slog lagets förra slog nästa i 46 % av fallen. Vi visar de fem senaste, senaste skytten först.</p>
    </div>
  );
}

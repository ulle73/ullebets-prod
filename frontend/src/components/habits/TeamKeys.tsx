import type { Finding } from '../../domain/habits';

/** The habits that clearly stand out, as sentences. */
export function TeamKeys({ findings, showTeam = false }: { findings: Finding[]; showTeam?: boolean }) {
  return (
    <ul className="habit-keys">
      {findings.map((row) => (
        <li key={`${row.teamName}:${row.key}`}>
          <strong>{row.value}</strong>
          <span>{showTeam ? <><b>{row.teamName}</b> {row.phrase}</> : `${row.phrase[0]!.toLocaleUpperCase('sv-SE')}${row.phrase.slice(1)}`}<small>Ligan {row.league} · {row.rank}</small></span>
        </li>
      ))}
    </ul>
  );
}

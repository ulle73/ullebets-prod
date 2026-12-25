import { ArrowDown, ArrowUp } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Choice } from '../components/Choice';
import { EntityLink } from '../components/EntityLink';
import { ShooterChoice, ShooterNote, ShooterTable, sortShooters, type ShooterView } from '../components/habits/ShooterTable';
import { SearchField } from '../components/SearchField';
import { Skeleton } from '../components/Skeleton';
import { StateNotice } from '../components/StateNotice';
import { TeamCrest } from '../components/TeamCrest';
import { useHabits, useSchedule } from '../data/queries';
import { dayName } from '../domain/count-bets';
import { TRAIT_KEYS, TRAITS, traitValue, type HabitTeam, type TraitKey } from '../domain/habits';
import { matchDetailPath } from '../domain/match-route';
import type { ScheduledMatch } from '../domain/types';

const PAGE = 40;

function nextMatches(matches: ScheduledMatch[], now: number) {
  const next = new Map<string, { note: string; to: string }>();
  for (const match of matches) {
    if (!match.startTime || match.state === 'finished' || Date.parse(match.startTime) < now) continue;
    for (const [team, against] of [[match.homeTeamKey, `hemma mot ${match.awayTeamName}`], [match.awayTeamKey, `borta mot ${match.homeTeamName}`]] as const) {
      if (team && !next.has(team)) next.set(team, { note: `${dayName(match.startTime)} ${against}`, to: matchDetailPath(match.matchKey) });
    }
  }
  return next;
}

function TeamTable({ teams }: { teams: HabitTeam[] }) {
  const [sort, setSort] = useState<{ key: TraitKey; high: boolean }>({ key: 'shots', high: true });
  const value = (team: HabitTeam) => team.habits.traits[sort.key]?.value ?? (sort.high ? -Infinity : Infinity);
  const rows = [...teams].sort((a, b) => (sort.high ? value(b) - value(a) : value(a) - value(b)));
  return (
    <div className="bet-table habit-grid">
      <table>
        <thead><tr><th scope="col">Lag</th>{TRAIT_KEYS.map((key) => {
          const active = sort.key === key;
          const Arrow = sort.high ? ArrowDown : ArrowUp;
          return <th scope="col" key={key} aria-sort={active ? (sort.high ? 'descending' : 'ascending') : 'none'}><button type="button" title={TRAITS[key].label} onClick={() => setSort({ key, high: active ? !sort.high : true })}>{TRAITS[key].short}{active && <Arrow size={13} aria-hidden="true" />}</button></th>;
        })}</tr></thead>
        <tbody>
          {rows.map((team) => (
            <tr key={team.teamKey}>
              <th scope="row"><EntityLink kind="team" id={team.teamKey} className="habit-grid__team"><TeamCrest name={team.teamName} teamKey={team.teamKey} size="xs" />{team.teamName}</EntityLink></th>
              {TRAIT_KEYS.map((key) => {
                const trait = team.habits.traits[key];
                return <td key={key} className={`${trait?.clear ? (trait.value > trait.leagueAverage ? 'is-high' : 'is-low') : ''}${sort.key === key ? ' is-sorted' : ''}`}>{trait ? traitValue(key, trait.value) : '—'}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function StatisticsPage() {
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState('');
  const [limit, setLimit] = useState(PAGE);
  const [now] = useState(() => Date.now());
  const query = useHabits();
  const schedule = useSchedule();
  const next = useMemo(() => nextMatches(schedule.data?.matches ?? [], now), [schedule.data, now]);
  const players = params.get('visa') === 'skyttar';
  const view: ShooterView = params.get('skott') === 'mal' ? 'onTarget' : 'shot';
  const line = { '1.5': 1.5, '2.5': 2.5 }[params.get('lina') ?? ''] ?? 0.5;
  const league = params.get('liga') ?? '';
  const change = (key: string, value: string) => {
    const changed = new URLSearchParams(params);
    if (value) changed.set(key, value);
    else changed.delete(key);
    setParams(changed, { replace: true });
    setLimit(PAGE);
  };

  const all = query.data?.teams ?? [];
  const leagues = (query.data?.leagues ?? []).filter((row) => all.some((team) => team.leagueKey === row.leagueKey));
  const chosen = players ? league : league || (leagues.find((row) => row.leagueKey === 'premier-league') ?? leagues[0])?.leagueKey || '';
  const teams = all.filter((team) => !chosen || team.leagueKey === chosen);
  const word = search.trim().toLocaleLowerCase('sv-SE');
  const shooters = players
    ? sortShooters(teams.flatMap((team) => team.habits.shooters.map((shooter) => ({ shooter, teamName: team.teamName, teamKey: team.teamKey, ...next.get(team.teamKey) })))
      .filter((row) => [row.shooter.name, row.teamName].some((name) => name?.toLocaleLowerCase('sv-SE').includes(word))), view, line)
    : [];

  return (
    <div className="page-stack bets-page">
      <header className="bets-header">
        <h1>Statistik</h1>
        <p>{players ? 'Vilka som brukar skjuta, och hur stor chansen är att de gör det i nästa match.' : 'Vad lagen brukar göra, jämfört med sin liga. Bara vanor som visat sig hålla från match till match.'}</p>
      </header>
      <div className="bet-filters">
        <Choice label="Lag eller skyttar" value={players ? 'skyttar' : ''} onChange={(value) => change('visa', value)} options={[['', 'Lag'], ['skyttar', 'Skyttar']]} />
        {players && <ShooterChoice view={view} onView={(value) => change('skott', value === 'shot' ? '' : 'mal')} line={line} onLine={(value) => change('lina', value === 0.5 ? '' : String(value))} />}
        {leagues.length > 0 && <select className="bet-select" aria-label="Liga" value={chosen} onChange={(event) => change('liga', event.target.value)}>{players && <option value="">Alla ligor</option>}{leagues.map((row) => <option value={row.leagueKey} key={row.leagueKey}>{row.leagueName}</option>)}</select>}
        {players && <SearchField label="Sök spelare eller lag" value={search} onChange={setSearch} />}
      </div>
      {query.isLoading ? <Skeleton title="Hämtar statistiken" rows={10} />
        : query.isError ? <StateNotice state="failed" title="Statistiken kunde inte hämtas" detail="Försök igen om en stund." />
          : !all.length ? <StateNotice state="empty" title="Siffrorna är inte klara än" detail="De räknas fram varje natt när matcherna är hämtade." />
            : players ? (shooters.length ? <>
              <ShooterTable view={view} line={line} rows={shooters.slice(0, limit)} />
              {shooters.length > limit && <button type="button" className="bet-more" onClick={() => setLimit(limit + PAGE)}>Visa fler</button>}
              <ShooterNote line={line} />
            </> : <StateNotice state="empty" title="Ingen träff" detail="Ändra sökningen eller välj en annan liga." />)
              : <><TeamTable teams={teams} /><p className="habit-note">Färgad siffra: tydligt högre (<span className="habit-key is-high">blå</span>) eller lägre (<span className="habit-key is-low">orange</span>) än ligan. Övriga skillnader kan vara slump. Tryck på en rubrik för att sortera.</p></>}
    </div>
  );
}

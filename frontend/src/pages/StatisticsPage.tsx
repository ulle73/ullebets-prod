import { PageTitle } from '../components/PageTitle';
import { ArrowDown, ArrowUp } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Choice, GroupedChoice } from '../components/Choice';
import { EntityLink } from '../components/EntityLink';
import { BookedNote, BookedTable, sortBooked } from '../components/habits/BookedTable';
import { LuckLists, LuckNote } from '../components/habits/LuckTable';
import { MeetingListNote, MeetingNote, PlayerCountChoice, PlayerCountNote, PlayerCountTable, sortPlayerCounts, type PlayerCount } from '../components/habits/PlayerCountTable';
import { MissingShots, ShooterChoice, ShooterNote, ShooterTable, sortShooters, type ShooterView } from '../components/habits/ShooterTable';
import { UpcomingCounts, upcomingCounts } from '../components/habits/UpcomingCounts';
import { SearchField } from '../components/SearchField';
import { Skeleton } from '../components/Skeleton';
import { StateNotice } from '../components/StateNotice';
import { TeamCrest } from '../components/TeamCrest';
import { Beliefs } from '../components/Beliefs';
import { Leads, type Question } from '../components/Leads';
import { LEAD_MINUTES } from '../domain/leads';
import { Favourites } from '../components/Favourites';
import { AddedTime } from '../components/AddedTime';
import { CardReasons } from '../components/CardReasons';
import { RareEventsTable } from '../components/RareEvents';
import { Referees } from '../components/Referees';
import { LeagueTable } from '../components/LeagueTable';
import { BetsTogether } from '../components/BetsTogether';
import { UnibetFees } from '../components/UnibetFees';
import { WhenToBet } from '../components/WhenToBet';
import { useHabits, useSchedule } from '../data/queries';
import { dayName } from '../domain/count-bets';
import { comingFavourites } from '../domain/favourites';
import { COUNT_NAMES, groupKeys, groupsIn, TRAITS, traitValue, type CountStat, type HabitTeam, type TraitGroup, type TraitKey } from '../domain/habits';
import { matchDetailPath } from '../domain/match-route';
import { MEETING_LINES, meetingChance } from '../domain/player-meeting';
import type { ScheduledMatch } from '../domain/types';

const PAGE = 40;
/** A chance further away than this would be counted again many times before the match. */
const SOON = 7 * 24 * 3_600_000;

function nextMatches(matches: ScheduledMatch[], now: number) {
  const next = new Map<string, { note: string; to: string; side: 'home' | 'away'; opponent: string | null; soon: boolean }>();
  for (const match of matches) {
    if (!match.startTime || match.state === 'finished' || Date.parse(match.startTime) < now) continue;
    for (const [team, against, side, opponent] of [[match.homeTeamKey, `hemma mot ${match.awayTeamName}`, 'home', match.awayTeamKey], [match.awayTeamKey, `borta mot ${match.homeTeamName}`, 'away', match.homeTeamKey]] as const) {
      if (team && !next.has(team)) next.set(team, { note: `${dayName(match.startTime)} ${against}`, to: matchDetailPath(match.matchKey), side, opponent, soon: Date.parse(match.startTime) - now < SOON });
    }
  }
  return next;
}

/** A link can ask for one habit: it is then sorted by and put first, or it would be off the side of a phone. */
const FIRST_IN: Record<string, TraitKey> = { elvan: 'newStarters', inkast: 'throwInShots', offside: 'offsidesAgainst' };

function TeamTable({ teams, group, first }: { teams: HabitTeam[]; group: TraitGroup; first?: TraitKey | undefined }) {
  const keys = groupKeys(group).filter((key) => teams.some((team) => team.habits.traits[key])).sort((a, b) => Number(b === first) - Number(a === first));
  const [chosen, setSort] = useState<{ key: TraitKey; high: boolean }>({ key: keys[0] ?? groupKeys(group)[0]!, high: true });
  const sort = keys.includes(chosen.key) || !keys.length ? chosen : { key: keys[0]!, high: true };
  const value = (team: HabitTeam) => team.habits.traits[sort.key]?.value ?? (sort.high ? -Infinity : Infinity);
  const rows = [...teams].sort((a, b) => (sort.high ? value(b) - value(a) : value(a) - value(b)));
  return (
    <div className={`bet-table habit-grid${keys.length < 6 ? ' habit-grid--few' : ''}`}>
      <table>
        <thead><tr><th scope="col">Lag</th>{keys.map((key) => {
          const active = sort.key === key;
          const Arrow = sort.high ? ArrowDown : ArrowUp;
          return <th scope="col" key={key} aria-sort={active ? (sort.high ? 'descending' : 'ascending') : 'none'}><button type="button" title={TRAITS[key].label} onClick={() => setSort({ key, high: active ? !sort.high : true })}>{TRAITS[key].short}{active && <Arrow size={13} aria-hidden="true" />}</button></th>;
        })}</tr></thead>
        <tbody>
          {rows.map((team) => (
            <tr key={team.teamKey}>
              <th scope="row"><EntityLink kind="team" id={team.teamKey} className="habit-grid__team"><TeamCrest name={team.teamName} teamKey={team.teamKey} size="xs" />{team.teamName}</EntityLink></th>
              {keys.map((key) => {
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

const QUESTION_IN: Record<string, Question> = { nasta: 'next', kvar: 'left', halvtid: 'half', tryck: 'spell', byte: 'change' };

const VIEWS: [string, [string, string][]][] = [
  ['Lag', [['', 'Vanor'], ['tur', 'Tur och otur'], ['ligor', 'Ligor']]],
  ['Spelare', [['skyttar', 'Skyttar'], ['kort', 'Kort'], ['fouls', 'Fouls, tacklingar, assist']]],
  ['Matcher', [['matcher', 'Kommande'], ['favoriter', 'Klara favoriter'], ['ledningar', 'Under matchen']]],
  ['Spel', [['kombinera', 'Kombinera'], ['tidigt', 'Spela tidigt?'], ['avgift', 'Unibets avgift'], ['myter', 'Stämmer det?']]],
];

const CARD_PARTS: ['' | 'orsaker' | 'domare', string][] = [['', 'Spelare'], ['orsaker', 'Orsaker'], ['domare', 'Domare']];

export function StatisticsPage() {
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState('');
  const [limit, setLimit] = useState(PAGE);
  const [now] = useState(() => Date.now());
  const query = useHabits();
  const schedule = useSchedule();
  const next = useMemo(() => nextMatches(schedule.data?.matches ?? [], now), [schedule.data, now]);
  const players = params.get('visa') === 'skyttar';
  const cards = params.get('visa') === 'kort';
  const part = cards ? CARD_PARTS.find(([key]) => key === params.get('del'))?.[0] ?? '' : '';
  const fouls = params.get('visa') === 'fouls';
  const counted: PlayerCount = ({ foulad: 'fouled', tacklingar: 'tackles', offside: 'offsides', passar: 'keyPasses', assist: 'assists' } as const)[params.get('raknar') ?? ''] ?? 'fouls';
  const coming = params.get('visa') === 'matcher';
  const lucky = params.get('visa') === 'tur';
  const fees = params.get('visa') === 'avgift';
  const beliefs = params.get('visa') === 'myter';
  const compared = params.get('visa') === 'ligor';
  const leads = params.get('visa') === 'ledningar';
  const pairs = params.get('visa') === 'kombinera';
  const timing = params.get('visa') === 'tidigt';
  const favourites = params.get('visa') === 'favoriter';
  const minute = LEAD_MINUTES.find((value) => value === params.get('minut')) ?? '45';
  // These cover every league at once and need neither league nor search.
  const measured = fees || beliefs || compared || leads || pairs || timing || favourites || part !== '';
  const against = params.get('mal') === 'emot';
  const stat = (Object.keys(COUNT_NAMES) as CountStat[]).find((key) => key === params.get('antal')) ?? 'offsides';
  const view: ShooterView = params.get('skott') === 'mal' ? 'onTarget' : 'shot';
  // Opens on the line that has a chance against the next opponent.
  const meeting = fouls && (counted === 'fouls' || counted === 'fouled') ? counted : null;
  const firstLine = meeting ? MEETING_LINES[meeting] : 0.5;
  const line = { '0.5': 0.5, '1.5': 1.5, '2.5': 2.5 }[params.get('lina') ?? ''] ?? firstLine;
  const group: TraitGroup = ({ kort: 'cards', stil: 'style' } as const)[params.get('vanor') ?? ''] ?? 'shots';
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
  const chosen = players || cards || fouls || coming || lucky ? league : league || (leagues.find((row) => row.leagueKey === 'premier-league') ?? leagues[0])?.leagueKey || '';
  const teams = all.filter((team) => !chosen || team.leagueKey === chosen);
  const groups = groupsIn(all.map((team) => team.habits));
  const forecasts = coming ? upcomingCounts((schedule.data?.matches ?? []).filter((match) => !chosen || match.leagueKey === chosen), all, stat, now) : [];
  const word = search.trim().toLocaleLowerCase('sv-SE');
  const named = (...names: (string | null)[]) => names.some((name) => name?.toLocaleLowerCase('sv-SE').includes(word));
  const booked = cards
    ? sortBooked(teams.flatMap((team) => (team.habits.booked ?? []).map((player) => ({ player, teamName: team.teamName, teamKey: team.teamKey, ...next.get(team.teamKey) })))
      .filter((row) => named(row.player.name, row.teamName)))
    : [];
  const habitsOf = new Map(fouls ? all.map((team) => [team.teamKey, team.habits]) : []);
  const counts = fouls
    ? sortPlayerCounts(teams.flatMap((team) => {
      const match = next.get(team.teamKey);
      return (team.habits.players ?? []).map((player) => ({ player, teamName: team.teamName, teamKey: team.teamKey, ...(match && { note: match.note, to: match.to }),
        chance: meeting && line === MEETING_LINES[meeting] && match?.soon ? meetingChance(player, meeting, match.side, habitsOf.get(match.opponent ?? '')) : null }));
    })
      .filter((row) => named(row.player.name, row.teamName)), counted, line)
    : [];
  // Nothing to choose until the statistics per player have been fetched.
  const views = all.some((team) => team.habits.players?.length) || fouls ? VIEWS : VIEWS.map(([name, options]): (typeof VIEWS)[number] => [name, options.filter(([key]) => key !== 'fouls')]);
  const shooters = players
    ? sortShooters(teams.flatMap((team) => team.habits.shooters.map((shooter) => ({ shooter, teamName: team.teamName, teamKey: team.teamKey, ...next.get(team.teamKey) })))
      .filter((row) => named(row.shooter.name, row.teamName)), view, line)
    : [];

  return (
    <div className="page-stack bets-page">
      <header className="bets-header">
        <PageTitle name="Statistik" /><h1>Statistik</h1>
        <p>{favourites ? 'Det här brukar favoriten få mer eller mindre av än motståndaren.' : timing ? 'Blir oddset bättre eller sämre om du väntar?' : pairs ? 'Vilka spel i samma match går in tillsammans? För dig som kombinerar.' : leads ? 'Så slutar matchen, vem som gör nästa mål och hur mycket som är kvar vid varje tidpunkt.' : compared ? 'Så skiljer sig ligorna åt i mål, hörnor, kort och skott.' : beliefs ? 'Vanliga sanningar om fotboll och spel, prövade mot våra egna matcher.' : fees ? 'Så mycket tar Unibet på varje sorts spel, räknat ur oddsen.' : lucky ? 'Lagen vars mål skiljer sig mest från chanserna de skapat eller släppt till.' : coming ? 'Lagen som väntas ligga högst över det normala i sina närmaste matcher.' : part === 'orsaker' ? 'Fouls, protester eller maskning, och hur ställningen i matchen ändrar det.' : part === 'domare' ? 'Hur ofta domarna i våra matcher visar kort.' : cards ? 'Spelarna som oftast får gult eller rött kort.' : fouls ? 'Vilka som foular, blir foulade, tacklar, är offside och passar fram till skott mest.' : players ? 'Vilka som brukar skjuta, och hur stor chansen är att de gör det i nästa match.' : 'Vad lagen brukar göra, jämfört med sin liga. Bara vanor som visat sig hålla från match till match.'}</p>
      </header>
      <div className="bet-filters">
        <GroupedChoice label="Vad som visas" value={favourites ? 'favoriter' : timing ? 'tidigt' : pairs ? 'kombinera' : leads ? 'ledningar' : compared ? 'ligor' : beliefs ? 'myter' : fees ? 'avgift' : lucky ? 'tur' : coming ? 'matcher' : cards ? 'kort' : fouls ? 'fouls' : players ? 'skyttar' : ''} onChange={(value) => change('visa', value)} groups={views} />
        {coming && <Choice label="Vad som räknas" value={stat} onChange={(value) => change('antal', value === 'offsides' ? '' : value)} options={Object.entries(COUNT_NAMES) as [CountStat, string][]} />}
        {lucky && <Choice label="Gjorda eller insläppta mål" value={against ? 'emot' : ''} onChange={(value) => change('mal', value)} options={[['', 'Gjorda mål'], ['emot', 'Insläppta mål']]} />}
        {!players && !cards && !fouls && !coming && !lucky && !measured && groups.length > 1 && <Choice label="Vilka vanor" value={group} onChange={(value) => change('vanor', { shots: '', style: 'stil', cards: 'kort' }[value])} options={groups} />}
        {cards && <Choice label="Vad om korten" value={part} onChange={(value) => change('del', value)} options={CARD_PARTS} />}
        {fouls && <PlayerCountChoice players={all.flatMap((team) => team.habits.players ?? [])} stat={counted} onStat={(value) => change('raknar', { fouls: '', fouled: 'foulad', tackles: 'tacklingar', offsides: 'offside', keyPasses: 'passar', assists: 'assist' }[value])} line={line} onLine={(value) => change('lina', value === firstLine ? '' : String(value))} />}
        {players && <ShooterChoice view={view} onView={(value) => change('skott', value === 'shot' ? '' : 'mal')} line={line} onLine={(value) => change('lina', value === 0.5 ? '' : String(value))} />}
        {!measured && leagues.length > 0 && <select className="bet-select" aria-label="Liga" value={chosen} onChange={(event) => change('liga', event.target.value)}>{(players || cards || fouls || coming || lucky) && <option value="">Alla ligor</option>}{leagues.map((row) => <option value={row.leagueKey} key={row.leagueKey}>{row.leagueName}</option>)}</select>}
        {(players || fouls || (cards && !part)) && <SearchField label="Sök spelare eller lag" value={search} onChange={setSearch} />}
      </div>
      {favourites ? <Favourites coming={comingFavourites(schedule.data?.matches ?? [], query.data?.teams ?? [], now)} loading={schedule.isLoading || query.isLoading} /> : timing ? <WhenToBet /> : pairs ? <BetsTogether /> : leads ? <Leads minute={minute} onMinute={(value) => change('minut', value === '45' ? '' : value)} question={QUESTION_IN[params.get('fraga') ?? ''] ?? 'end'} onQuestion={(value) => change('fraga', Object.keys(QUESTION_IN).find((key) => QUESTION_IN[key] === value) ?? '')} /> : beliefs ? <Beliefs /> : fees ? <UnibetFees /> : part === 'orsaker' ? <CardReasons /> : part === 'domare' ? <Referees /> : query.isLoading ? <Skeleton title="Hämtar statistiken" rows={10} />
        : query.isError ? <StateNotice state="failed" title="Statistiken kunde inte hämtas" detail="Försök igen om en stund." />
          : !all.length ? <StateNotice state="empty" title="Siffrorna är inte klara än" detail="De räknas fram varje natt när matcherna är hämtade." />
            : compared ? (leagues.some((row) => row.numbers) ? <><LeagueTable leagues={leagues} /><RareEventsTable /><AddedTime /></>
              : <StateNotice state="empty" title="Siffrorna är inte klara än" detail="Ligorna räknas fram varje natt när matcherna är hämtade." />)
            : lucky ? (teams.some((team) => team.habits.luck) ? <><LuckLists view={against ? 'against' : 'for'} rows={teams.flatMap((team) => (team.habits.luck ? [{ teamKey: team.teamKey, teamName: team.teamName, luck: team.habits.luck }] : []))} /><LuckNote /></>
              : <StateNotice state="empty" title="Inget att visa just nu" detail="Vi har inte jämfört mål och chanser för den här ligan än." />)
            : coming ? (schedule.isLoading ? <Skeleton title="Hämtar matcherna" rows={10} /> : forecasts.length ? <>
              <UpcomingCounts rows={forecasts.slice(0, limit)} stat={stat} />
              {forecasts.length > limit && <button type="button" className="bet-more" onClick={() => setLimit(limit + PAGE)}>Visa fler</button>}
              <p className="habit-note">Räknat på vad laget brukar göra och vad motståndaren brukar locka fram. Domaren är inte med. Listan är inga speltips. För tacklingar och inkast kan du öppna matchen och se chansen för över och under. För de andra höll den inte i vårt test.</p>
            </> : <StateNotice state="empty" title="Inget att visa just nu" detail="De väntade antalen räknas fram en gång per dygn för matcher som är inlagda. Prova en annan liga eller kom tillbaka senare." />)
            : cards ? (booked.length ? <>
              <BookedTable rows={booked.slice(0, limit)} />
              {booked.length > limit && <button type="button" className="bet-more" onClick={() => setLimit(limit + PAGE)}>Visa fler</button>}
              <BookedNote />
            </> : <StateNotice state="empty" title={word ? 'Ingen träff' : 'Inget att visa just nu'} detail={word ? 'Ändra sökningen eller välj en annan liga.' : 'Korten räknas fram en gång per dygn. För en ny liga kan de saknas helt.'} />)
            : fouls ? (counts.length ? <>
              <PlayerCountTable stat={counted} line={line} rows={counts.slice(0, limit)} />
              {counts.length > limit && <button type="button" className="bet-more" onClick={() => setLimit(limit + PAGE)}>Visa fler</button>}
              {meeting && counts.some((row) => row.chance !== null) && <><MeetingNote stat={meeting} /><MeetingListNote stat={meeting} /></>}
              <PlayerCountNote stat={counted} />
            </> : <StateNotice state="empty" title={word ? 'Ingen träff' : 'Inget att visa just nu'} detail={word ? 'Ändra sökningen eller välj en annan liga.' : 'Statistiken per spelare är inte hämtad för den här ligan än.'} />)
            : players ? (shooters.length ? <>
              <MissingShots shooters teams={teams.map((team) => ({ name: team.teamName ?? team.teamKey, habits: team.habits }))} />
              <ShooterTable view={view} line={line} rows={shooters.slice(0, limit)} />
              {shooters.length > limit && <button type="button" className="bet-more" onClick={() => setLimit(limit + PAGE)}>Visa fler</button>}
              <ShooterNote line={line} view={view} shooters={shooters.map((row) => row.shooter)} />
            </> : word ? <StateNotice state="empty" title="Ingen träff" detail="Ändra sökningen eller välj en annan liga." /> : <StateNotice state="empty" title="Inget att visa just nu" detail="Skotten är inte hämtade för den här ligan än. Välj en annan liga." />)
              : <>{group === 'style' && <MissingShots teams={teams.map((team) => ({ name: team.teamName ?? team.teamKey, habits: team.habits }))} />}<TeamTable key={group} teams={teams} group={group} first={FIRST_IN[params.get('forst') ?? '']} /><p className="habit-note">Färgad siffra: tydligt högre (<span className="habit-key is-high">blå</span>) eller lägre (<span className="habit-key is-low">orange</span>) än ligan. Övriga skillnader kan vara slump. Tryck på en rubrik för att sortera.</p></>}
    </div>
  );
}

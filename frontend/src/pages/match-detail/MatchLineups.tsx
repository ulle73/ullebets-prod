import { every, refereeNote, type Lineup, type LineupPlayer, type LineupTeam, type Referee } from '../../domain/lineup';
import { count } from '../../domain/count-bets';
import { formatKickoff } from '../../domain/formatters';

const LINES: [string, string][] = [['G', 'Målvakt'], ['D', 'Försvar'], ['M', 'Mittfält'], ['F', 'Anfall']];
const names = (players: LineupPlayer[]) => players.flatMap((player) => player.name?.replaceAll(' ', '\u00a0') ?? []).join(', ');

function Team({ name, tone, team }: { name: string; tone: 'home' | 'away'; team: LineupTeam }) {
  const rows: [string, string][] = [
    ...LINES.map(([position, label]): [string, string] => [label, names(team.starters.filter((player) => player.position === position))]),
    ['Saknas', names(team.missing.filter((player) => !player.doubtful))],
    ['Osäkra', names(team.missing.filter((player) => player.doubtful))],
  ];
  return (
    <div>
      <h3 className={`team-dot team-dot--${tone}`}>{name}{team.formation && <span>{team.formation}</span>}</h3>
      <dl>{rows.map(([label, players]) => players && <div key={label}><dt>{label}</dt><dd>{players}</dd></div>)}</dl>
    </div>
  );
}

export function MatchLineups({ lineup, referee, homeName, awayName }: { lineup: Lineup | null | undefined; referee: Referee | null | undefined; homeName: string; awayName: string }) {
  if (!lineup && !referee) return null;
  return (
    <section className="analytics-panel" aria-label={lineup ? 'Startelvor' : 'Domare'}>
      <header className="analytics-section-title">
        <h2>{lineup ? 'Startelvor' : 'Domare'}</h2>
        {lineup && <span>{lineup.confirmed ? `Bekräftade ${formatKickoff(lineup.seenAt)}` : 'Preliminära, inte bekräftade'}</span>}
      </header>
      {lineup && <div className="lineups"><Team name={homeName} tone="home" team={lineup.home} /><Team name={awayName} tone="away" team={lineup.away} /></div>}
      {referee && <p className="habit-note">Domare: <strong>{referee.name}</strong>{referee.yellowPerGame !== null && `, ${count(referee.yellowPerGame)} gula kort per match i karriären`}{every(referee.redPerGame) && ` och en utvisning ${every(referee.redPerGame)}`}.{refereeNote(referee) && ` ${refereeNote(referee)}`}</p>}
    </section>
  );
}

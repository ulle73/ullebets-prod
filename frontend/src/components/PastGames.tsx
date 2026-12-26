import { useState } from 'react';
import { OUTCOME_WORD, outcome } from '../domain/recent';
import type { PastGame } from '../domain/team-stats';
import { EntityLink } from './EntityLink';
import { TeamCrest } from './TeamCrest';

const SHOWN = 10;
const day = (date: string, thisYear: string) => new Date(`${date}T12:00:00Z`).toLocaleDateString('sv-SE', { day: 'numeric', month: 'short', ...(date.startsWith(thisYear) ? {} : { year: 'numeric' }), timeZone: 'Europe/Stockholm' });

/** Every match behind the team's numbers, with the team's own goals first. */
export function PastGames({ title, games }: { title: string; games: PastGame[] }) {
  const [all, setAll] = useState(false);
  const thisYear = games[0]?.date?.slice(0, 4) ?? '';
  return (
    <section className="team-section past-games">
      <h2>{title}</h2>
      <div className="recent">
        <table>
          <thead><tr><th scope="col">Motståndare</th><th scope="col">Resultat</th></tr></thead>
          <tbody>
            {(all ? games : games.slice(0, SHOWN)).map((game, index) => {
              const [scored, conceded] = game.atHome ? [game.homeScore, game.awayScore] : [game.awayScore, game.homeScore];
              const result = scored === null || conceded === null ? null : outcome({ scored, conceded });
              return (
                <tr key={game.matchKey ?? game.matchId ?? index}>
                  <th scope="row"><div><TeamCrest name={game.opponentName} teamKey={game.opponentTeamKey} size="xs" /><span><EntityLink kind="team" id={game.opponentTeamKey}>{game.opponentName ?? 'Okänd motståndare'}</EntityLink><small>{game.date ? `${day(game.date, thisYear)}, ` : ''}{game.atHome ? 'hemma' : 'borta'}</small></span></div></th>
                  <td>{result && <b className={`recent__chip is-${result}`} title={OUTCOME_WORD[result]}>{result}</b>}<EntityLink kind="match" id={game.matchKey}>{result ? `${scored}–${conceded}` : 'Match'}</EntityLink></td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {games.length > SHOWN && <button type="button" className="builder-more" onClick={() => setAll(!all)}>{all ? 'Visa färre' : `Visa alla ${games.length}`}</button>}
      </div>
      <p className="habit-note">Matcherna bakom lagets nyckeltal. Lagets egna mål står först.</p>
    </section>
  );
}

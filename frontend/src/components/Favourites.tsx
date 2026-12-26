import { useState } from 'react';
import { Link } from 'react-router-dom';
import { when } from '../domain/count-bets';
import { FAVOURITE_LINES, FAVOURITE_STATES, FAVOURITES, type ComingFavourite, type StateShots } from '../domain/favourites';
import { matchDetailPath } from '../domain/match-route';
import { one } from '../domain/recent';
import { Choice } from './Choice';

const PAGE = 20;
const change = ({ change: percent, real }: StateShots) => (percent === null ? 'Utgångsläget' : `${percent > 0 ? '+' : '−'}${Math.abs(percent)}\u00a0%${real ? '' : ', kan vara slump'}`);

/** What a clear favourite usually has against its opponent, and the coming matches that are of that kind. */
export function Favourites({ coming, loading }: { coming: ComingFavourite[]; loading: boolean }) {
  const [side, setSide] = useState<'home' | 'away'>('home');
  const [limit, setLimit] = useState(PAGE);
  const { matches, rows } = FAVOURITES[side];
  return (
    <>
      <section className="favourites">
        <Choice label="Var favoriten spelar" value={side} onChange={setSide} options={[['home', 'Favoriten hemma'], ['away', 'Favoriten borta']]} />
        <div className="bet-table favourite-table">
          <table>
            <thead><tr><th scope="col">Per match</th><th scope="col"><span className="team-dot">Favoriten</span></th><th scope="col"><span className="team-dot team-dot--away">Motståndaren</span></th><th scope="col">Vem får flest?</th></tr></thead>
            <tbody>{rows.map(({ name, favourite, other, most, real }) => (
              <tr key={name}>
                <th scope="row">{name}{!real && <small>Kan vara slump</small>}</th>
                <td>{favourite > other ? <strong>{one(favourite)}</strong> : one(favourite)}</td>
                <td>{other > favourite ? <strong>{one(other)}</strong> : one(other)}</td>
                <td>
                  <div className="most-bar" aria-hidden="true"><i style={{ flexGrow: most[0] }} /><i className="is-equal" style={{ flexGrow: most[1] }} /><i className="is-other" style={{ flexGrow: most[2] }} /></div>
                  <div className="most-text"><span><span className="sr-only">Favoriten </span>{most[0]}{'\u00a0'}%</span><span>lika {most[1]}{'\u00a0'}%</span><span><span className="sr-only">Motståndaren </span>{most[2]}{'\u00a0'}%</span></div>
                </td>
              </tr>
            ))}</tbody>
          </table>
        </div>
        <p className="habit-note">Från {matches} matcher där favoriten väntades göra minst 0,7 fler mål. Skillnaderna håller även när vi räknar bort hemmafördelen och ligan, utom för offside.</p>
        <div className="favourite-odds">
          <h2>Vad händer när ställningen ändras?</h2>
          <p>Hamnar favoriten i underläge skjuter den mer, men mest för att det alltid skjuts mer sent i matchen. Störst är ändringen när favoriten leder: den slår av på takten och motståndaren vaknar.</p>
          <div className="bet-table expected-counts">
            <table>
              <thead><tr><th scope="col">Skott på 30 minuter</th><th scope="col"><span className="team-dot team-dot--home">Favoriten</span></th><th scope="col"><span className="team-dot team-dot--away">Motståndaren</span></th></tr></thead>
              <tbody>{FAVOURITE_STATES.map(({ name, ...sides }) => (
                <tr key={name}><th scope="row">{name}</th>{[sides.favourite, sides.other].map((state, at) => <td key={at}><strong>{one(state.shots)}</strong><small>{change(state)}</small></td>)}</tr>
              ))}</tbody>
            </table>
          </div>
          <small>Procenten är mot när det står lika vid samma tid i matchen. 280 matcher utan rött kort, utan straffar. Favoriten låg under i 89 av dem.</small>
        </div>
        <div className="favourite-odds">
          <h2>Går det att tjäna på?</h2>
          <p>Inte på skotten. Unibet har redan räknat in vem som är favorit. Den som spelade 100&nbsp;kr på över på favoritens skott fick i snitt tillbaka 89&nbsp;kr.</p>
          <div className="bet-table expected-counts">
            <table>
              <thead><tr><th scope="col">Så blev det mot Unibets lina</th><th scope="col"><span className="team-dot team-dot--home">Favoriten</span></th><th scope="col"><span className="team-dot team-dot--away">Motståndaren</span></th></tr></thead>
              <tbody>{FAVOURITE_LINES.map(({ name, ...sides }) => (
                <tr key={name}><th scope="row">{name}</th>{[sides.favourite, sides.other].map(([line, was], at) => <td key={at}><strong>{one(was)}</strong><small>Lina {one(line)}</small></td>)}</tr>
              ))}</tbody>
            </table>
          </div>
          <p>För hörnor, kort och offside har vi för få matcher för att säga säkert. Inget av spelen vi provade gav en säker vinst.</p>
          <small>Snitt från 150 till 168 matcher med Unibets sista odds före avspark, juli till december 2026. Det säger inget säkert om kommande matcher.</small>
        </div>
      </section>
      <section className="favourites" aria-labelledby="coming-favourites">
        <h2 id="coming-favourites">Kommande klara favoriter</h2>
        {coming.length ? <>
          <div className="bet-table upcoming-counts">
            <table>
              <thead><tr><th scope="col">Favorit och match</th><th scope="col">Väntade mål</th><th scope="col">Emot</th></tr></thead>
              <tbody>{coming.slice(0, limit).map(({ match, side: at, goals }) => (
                <tr key={match.matchKey}>
                  <th scope="row"><Link to={matchDetailPath(match.matchKey)}>{at === 'home' ? match.homeTeamName : match.awayTeamName}<small>{when(match.startTime!)}, {at === 'home' ? `hemma mot ${match.awayTeamName}` : `borta mot ${match.homeTeamName}`}</small></Link></th>
                  <td><strong>{one(goals[at === 'home' ? 0 : 1])}</strong></td><td>{one(goals[at === 'home' ? 1 : 0])}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
          {coming.length > limit && <button type="button" className="bet-more" onClick={() => setLimit(limit + PAGE)}>Visa fler</button>}
        </> : <p className="habit-note">{loading ? 'Hämtar matcherna.' : 'Ingen inlagd match har en klar favorit just nu.'}</p>}
      </section>
    </>
  );
}

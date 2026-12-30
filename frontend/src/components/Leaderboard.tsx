import { Link } from 'react-router-dom';
import { useLeaderboard } from '../data/queries';
import { percent, units, when, type LeaderResult, type LeaderVerdict, type LeaderboardModel } from '../domain/count-bets';
import { BookMark } from './BookColumns';
import { StateNotice } from './StateNotice';

const names: Record<LeaderboardModel['model'], [string, string, string]> = {
  average_218: ['Modell 218', 'Våra egna siffror mot Unibets odds', 'bolag=unibet'],
  count_model_v1: ['Dagens modell', 'Den äldre modellen, mot Unibets odds', 'bolag=unibet&modell=dagens'],
  bet365: ['218 på bet365', 'Samma prognos mot bet365:s odds', 'bolag=bet365'],
  bestPrice: ['Bästa pris', '218 hos det bolag som betalar mest', 'visa=pris'],
  disagreement: ['Oense bolag', 'Unibet och bet365 mot varandra', 'visa=oense'],
  pinnacle: ['Pinnacle som domare', 'Hörnor som Pinnacle värderar högre', 'visa=oense&domare=pinnacle'],
  lineups: ['Med startelvor', '218 när laguttagningen är klar', 'visa=elvor'],
  conditions: ['Väder och tränare', '218 med vind, regn och ny tränare', 'visa=vader'],
  locks: ['Lås vinsten', 'Spelar båda sidor när oddsen rört sig', 'visa=las'],
  standing: ['Linor som står still', 'bet365 när måloddsen rört sig men inte linan', 'visa=still'],
  goals: ['Mål på bet365', 'Målodds som Pinnacle värderar högre', 'visa=mal'],
  asianCorners: ['Asiatiska hörnor', 'bet365:s hörnor som Pinnacle värderar högre', 'visa=asiatiska'],
  style: ['Skottland och Portugal', 'Skott på mål i två ligor 218 inte kan', 'visa=ligor'],
  agreement: ['Två håller med', 'Vår prognos och bolagen säger samma sak', 'visa=ense'],
};
const verdicts: Record<LeaderVerdict['status'], string> = { early: 'För tidigt', promising: 'Lovande', even: 'Oavgjort', drop: 'Lägg ner' };
const tone = (value: number | null) => (value === null ? undefined : value >= 0 ? 'is-won' : 'is-lost');
const atBook = (row: LeaderResult) => (row.settled ? units(row.profit) : row.bets ? `${row.bets} väntar` : '—');

/** These pages can show only the safer bets, so the choice follows along. */
const follows = ['average_218', 'bet365'];

function Row({ row, looks, safe }: { row: LeaderboardModel; looks: number[]; safe: boolean }) {
  const [name, about, search] = names[row.model];
  return (
    <tr>
      <th scope="row">{row.place !== null && `${row.place}. `}<Link to={`/spel?${search}${safe && follows.includes(row.model) ? '&styrka=sakrare' : ''}`}>{name}</Link><span>{about}</span></th>
      {row.verdict && <td data-label="Dom"><em className={`leader-verdict is-${row.verdict.status}`}>{verdicts[row.verdict.status]}</em><small>{row.verdict.bets !== null ? `efter ${row.verdict.bets} spel` : row.since.settled ? `${row.since.settled} av ${looks[0]} nya spel` : `kommer efter ${looks[0]} nya spel`}</small></td>}
      <td data-label="Värde" className={tone(row.worth.average)}>{percent(row.worth.average)}{row.worth.bets > 0 && <small>{row.worth.spread !== null && `± ${percent(row.worth.spread).replace('+', '')}, `}{row.worth.bets} spel</small>}</td>
      <td data-label="Resultat" className={tone(row.profit)}>{units(row.profit)}{row.settled > 0 && <small>{row.won} av {row.settled} vunna</small>}</td>
      <td data-label="Unibet">{atBook(row.books.unibet)}</td>
      <td data-label="bet365">{atBook(row.books.bet365)}</td>
    </tr>
  );
}

/** Every paper model on the same matches, measured the same way. */
export function Leaderboard({ safe }: { safe: boolean }) {
  const query = useLeaderboard(safe);
  const data = query.data;
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar topplistan" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Topplistan kunde inte hämtas" detail="Försök igen om en stund." />;
  const settled = data.models.some((row) => row.settled > 0);
  return (
    <section className="bet-day">
      <h2>Topplistan</h2>
      <p className="bets-trained">{safe
        ? 'Bara de säkrare spelen, från de modeller som märker sina spel. Ett säkrare spel är värt mer än det kostar även om vi bara har rätt till tre fjärdedelar. Domen och placeringen gäller alla spel, så de visas inte här.'
        : `Siffrorna visar alla rättade spel hittills. Domen och placeringen räknar bara matcher från ${when(data.begin)}, så att alla modeller startar lika. Äldre spel syns i siffrorna men räknas inte mot de ${data.looks[0]}. Varje match och typ av spel räknas en gång. Spel som är tillagda i efterhand räknas inte.`}</p>
      {!settled && <p className="bets-trained">{safe ? 'Inget säkrare spel' : 'Inget spel'} är rättat än. Siffrorna kommer några timmar efter de första matcherna.</p>}
      <div className="bet-table bet-table--stack leaderboard">
        <table aria-label="Topplistan">
          <thead><tr><th scope="col">Modell</th>{!safe && <th scope="col">Dom</th>}<th scope="col">Värde mot sista oddset</th><th scope="col">Resultat</th><th scope="col"><BookMark book="unibet" /></th><th scope="col"><BookMark book="bet365" /></th></tr></thead>
          <tbody>{data.models.map((row) => <Row row={row} looks={data.looks} safe={safe} key={row.model} />)}</tbody>
        </table>
      </div>
      <p className="bets-explain"><strong>Värde mot sista oddset</strong> visar vad spelet var värt enligt oddset strax före avspark, när bolagets avgift är borträknad. Över noll är bra. Det säger mer än vinst och förlust i början, eftersom turen spelar mindre roll. Avgiften är uppskattad. Har bet365 flyttat gränsen räknar vi om det nya oddset till vår gräns. ”Linor som står still” mäts mot Unibets sista odds, eftersom modellen tror att bet365:s egen lina är fel.</p>
      {!safe && <p className="bets-explain"><strong>Domen</strong> {`sätts två gånger: efter ${data.looks[0]} och efter ${data.looks[1]} nya rättade spel. Lovande betyder att värdet säkert är över noll och att modellen gått plus. Lägg ner betyder att den säkert är för dålig. Däremellan är det oavgjort. Ingen modell stoppas automatiskt.`}</p>}
      {!safe && <p className="bets-explain">{`Med ${data.models.length} modeller ser någon nästan alltid bra ut av ren tur. Därför är kravet hårdare än om vi bara hade en, och en modell får ingen placering förrän den har ${data.placed} nya spel med ett känt sista odds. Lovande är inte samma sak som bevisat.`}</p>}
    </section>
  );
}

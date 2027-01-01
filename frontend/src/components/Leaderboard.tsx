import { ArrowDown, ArrowUp } from 'lucide-react';
import type { ReactNode } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useLeaderboard } from '../data/queries';
import { percent, units, when, type LeaderResult, type LeaderVerdict, type LeaderboardModel } from '../domain/count-bets';
import { FEW, isLeaderSort, leaderSorts, sortLeaders, type LeaderSort } from '../domain/leaderboard-sort';
import { BookMark } from './BookColumns';
import { modelNames } from './model-names';
import { StakesByValue } from './StakesByValue';
import { StateNotice } from './StateNotice';

const verdicts: Record<LeaderVerdict['status'], string> = { early: 'För tidigt', promising: 'Lovande', even: 'Oavgjort', drop: 'Lägg ner' };
const tone = (value: number | null) => (value === null ? undefined : value >= 0 ? 'is-won' : 'is-lost');
const atBook = (row: LeaderResult) => (row.settled ? <>{units(row.profit)}<small>{percent(row.roi)}</small></> : row.bets ? `${row.bets} väntar` : '—');

/** These pages can show only the safer bets, so the choice follows along. */
const follows = ['average_218', 'bet365'];

function Row({ row, looks, safe, placed }: { row: LeaderboardModel; looks: number[]; safe: boolean; /** The place is about the usual order, so it is left out when sorted by something else. */ placed: boolean }) {
  const [name, about, search] = modelNames[row.model];
  return (
    <tr>
      <th scope="row">{placed && row.place !== null && `${row.place}. `}<Link to={`/spel?${search}${safe && follows.includes(row.model) ? '&styrka=sakrare' : ''}`}>{name}</Link><span>{about}</span></th>
      {row.verdict && <td data-label="Dom"><em className={`leader-verdict is-${row.verdict.status}`}>{verdicts[row.verdict.status]}</em><small>{row.verdict.bets !== null ? `efter ${row.verdict.bets} spel` : row.since.settled ? `${row.since.settled} av ${looks[0]} nya spel` : `kommer efter ${looks[0]} nya spel`}</small></td>}
      <td data-label="Slog sista oddset" className={row.close?.average ? tone(row.close.average) : undefined}>{percent(row.close?.average ?? null)}{row.close && row.close.bets > 0 && <><small>{`${row.close.beat} av ${row.close.bets} spel`}</small><small className="is-toned">{`ihop ${units(row.close.total)}`}</small></>}</td>
      <td data-label="Värde utan avgift" className={tone(row.worth.average)}>{percent(row.worth.average)}{row.worth.bets > 0 && <small>{row.worth.spread !== null && `± ${percent(row.worth.spread).replace('+', '')}, `}{row.worth.bets} spel</small>}</td>
      <td data-label="ROI" className={tone(row.roi)}>{percent(row.roi)}{row.settled > 0 && <small>{row.settled} spel</small>}</td>
      <td data-label="Resultat" className={tone(row.profit)}>{units(row.profit)}{row.settled > 0 && <small>{row.won} av {row.settled} vunna</small>}</td>
      <td data-label="Unibet">{atBook(row.books.unibet)}</td>
      <td data-label="bet365">{atBook(row.books.bet365)}</td>
    </tr>
  );
}

type Order = { sort: LeaderSort | null; rising: boolean; onSort: (sort: LeaderSort | null, rising: boolean) => void };

/** A column to sort by. The first press puts the highest first, the next one turns it around. */
function SortHead({ by, order, children }: { by: LeaderSort; order: Order; children: ReactNode }) {
  const on = order.sort === by;
  return (
    <th scope="col" aria-sort={on ? (order.rising ? 'ascending' : 'descending') : 'none'}>
      <button type="button" onClick={() => order.onSort(by, on && !order.rising)}>{children}{on && (order.rising ? <ArrowUp size={13} aria-hidden="true" /> : <ArrowDown size={13} aria-hidden="true" />)}</button>
    </th>
  );
}

/** Every paper model on the same matches, measured the same way. */
export function Leaderboard({ safe }: { safe: boolean }) {
  const query = useLeaderboard(safe);
  const data = query.data;
  const [params, setParams] = useSearchParams();
  const wanted = params.get('sortera');
  const onSort = (sort: LeaderSort | null, rising: boolean) => {
    const next = new URLSearchParams(params);
    next.delete('sortera');
    next.delete('ordning');
    if (sort) next.set('sortera', sort);
    if (sort && rising) next.set('ordning', 'stigande');
    setParams(next, { replace: true });
  };
  const order: Order = { sort: isLeaderSort(wanted) ? wanted : null, rising: params.get('ordning') === 'stigande', onSort };
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar modellerna" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Modellerna kunde inte hämtas" detail="Försök igen om en stund." />;
  const settled = data.models.some((row) => row.settled > 0);
  const { ranked, few } = order.sort ? sortLeaders(data.models, order.sort, order.rising) : { ranked: data.models, few: [] };
  const rows = (models: LeaderboardModel[]) => models.map((row) => <Row row={row} looks={data.looks} safe={safe} placed={!order.sort} key={row.model} />);
  return (
    <section className="bet-day">
      <h2>Alla modeller</h2>
      <p className="bets-trained">{safe
        ? 'Bara de säkrare spelen, från de modeller som märker sina spel. Ett säkrare spel är värt mer än det kostar även om vi bara har rätt till tre fjärdedelar. Domen och placeringen gäller alla spel, så de visas inte här.'
        : `Siffrorna visar alla rättade spel hittills. Domen och placeringen räknar bara matcher från ${when(data.begin)}, så att alla modeller startar lika. Äldre spel syns i siffrorna men räknas inte mot de ${data.looks[0]}. Varje match och typ av spel räknas en gång. Spel som är tillagda i efterhand räknas inte.`}</p>
      {!settled && <p className="bets-trained">{safe ? 'Inget säkrare spel' : 'Inget spel'} är rättat än. Siffrorna kommer några timmar efter de första matcherna.</p>}
      <div className="leader-sort">
        <label>Sortera på
          <select className="bet-select" value={order.sort ?? ''} onChange={(event) => onSort(isLeaderSort(event.target.value) ? event.target.value : null, false)}>
            <option value="">{safe ? 'Ingen sortering' : 'Dom och placering'}</option>
            {Object.entries(leaderSorts).map(([key, { name }]) => <option value={key} key={key}>{name}</option>)}
          </select>
        </label>
        {order.sort && <button type="button" onClick={() => onSort(order.sort, !order.rising)}>{order.rising ? <ArrowUp size={16} aria-hidden="true" /> : <ArrowDown size={16} aria-hidden="true" />}{order.rising ? 'Lägst först' : 'Högst först'}</button>}
      </div>
      <div className="bet-table bet-table--stack leaderboard">
        <table aria-label="Alla modeller">
          <thead><tr><th scope="col">Modell</th>{!safe && <th scope="col">Dom</th>}<SortHead by="close" order={order}>Slog sista oddset</SortHead><SortHead by="worth" order={order}>Värde utan avgift</SortHead><SortHead by="roi" order={order}>ROI</SortHead><SortHead by="profit" order={order}>Resultat</SortHead><SortHead by="unibet" order={order}><BookMark book="unibet" /></SortHead><SortHead by="bet365" order={order}><BookMark book="bet365" /></SortHead></tr></thead>
          <tbody>{rows(ranked)}</tbody>
          {few.length > 0 && <tbody><tr className="leader-few"><th scope="rowgroup" colSpan={safe ? 7 : 8}>Färre än {FEW} spel att räkna på<span>Här avgör slumpen, så de jämförs inte med de andra.</span></th></tr>{rows(few)}</tbody>}
        </table>
      </div>
      <p className="bets-explain"><strong>ROI</strong> är resultatet delat med insatsen, med lika stor insats på varje spel. +10 % betyder 10 kronor i vinst för varje 100 kronor som satsats. Under varje bolag står resultatet där och ROI där. Efter få spel visar ROI mest tur och otur.</p>
      <p className="bets-explain"><strong>Slog sista oddset</strong> visar hur mycket högre våra odds var än de sista, i snitt per spel. Under står hur många spel som slog det och vad allt blir ihopräknat. Jämför snittet, för summan växer med antalet spel. Bolagets avgift ligger kvar i det sista oddset, så plus här är inte samma sak som vinst. Har bolaget flyttat gränsen finns inget odds att jämföra med, och då räknas spelet inte med här.</p>
      <p className="bets-explain"><strong>Värde utan avgift</strong> visar vad spelet var värt enligt oddset strax före avspark, när bolagets avgift är borträknad. Över noll är bra. Det säger mer än vinst och förlust i början, eftersom turen spelar mindre roll. Avgiften är uppskattad. Har bet365 flyttat gränsen räknar vi om det nya oddset till vår gräns. ”Linor som står still” mäts mot Unibets sista odds, eftersom modellen tror att bet365:s egen lina är fel.</p>
      {!safe && <p className="bets-explain"><strong>Domen</strong> {`sätts två gånger: efter ${data.looks[0]} och efter ${data.looks[1]} nya rättade spel. Lovande betyder att värdet säkert är över noll och att modellen gått plus. Lägg ner betyder att den säkert är för dålig. Däremellan är det oavgjort. Ingen modell stoppas automatiskt.`}</p>}
      {!safe && <p className="bets-explain">{`Med ${data.models.length} modeller ser någon nästan alltid bra ut av ren tur. Därför är kravet hårdare än om vi bara hade en, och en modell får ingen placering förrän den har ${data.placed} nya spel med ett känt sista odds. Lovande är inte samma sak som bevisat.`}</p>}
      {settled && <StakesByValue data={data} />}
    </section>
  );
}

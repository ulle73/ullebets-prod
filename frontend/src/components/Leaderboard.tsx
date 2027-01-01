import { ArrowDown, ArrowUp } from 'lucide-react';
import type { ReactNode } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useLeaderboard } from '../data/queries';
import { bookNames, leaderStats, odds, percent, units, when, type LeaderChoice, type LeaderResult, type LeaderVerdict, type LeaderboardModel } from '../domain/count-bets';
import { FEW, isLeaderSort, leaderSorts, sortLeaders, type LeaderSort } from '../domain/leaderboard-sort';
import { BookMark } from './BookColumns';
import { modelNames } from './model-names';
import { StakesByValue } from './StakesByValue';
import { StateNotice } from './StateNotice';

const verdicts: Record<LeaderVerdict['status'], string> = { early: 'För tidigt', promising: 'Lovande', even: 'Oavgjort', drop: 'Lägg ner' };
const tone = (value: number | null) => (value === null ? undefined : value >= 0 ? 'is-won' : 'is-lost');
const atBook = (row: LeaderResult) => (row.settled ? <>{units(row.profit)}<small>{percent(row.roi)}</small></> : row.bets ? `${row.bets} väntar` : '—');

/** These pages can show only the safer bets, and the others one kind of bet, so the choice follows along. */
const labelled = ['average_218', 'bet365'];
const sorted = [...labelled, 'count_model_v1', 'bestPrice', 'lineups', 'conditions', 'disagreement', 'agreement', 'standing', 'locks'];
const pageOf = (row: LeaderboardModel, { safe, stat, stakes }: LeaderChoice) =>
  `/spel?${modelNames[row.model][2]}${stat && sorted.includes(row.model) ? `&typ=${stat}` : ''}${safe && labelled.includes(row.model) ? '&styrka=sakrare' : ''}${stakes ? `&insats=${stakes}` : ''}`;

function Row({ row, looks, choice, placed }: { row: LeaderboardModel; looks: number[]; choice: LeaderChoice; /** The place is about the usual order, so it is left out when sorted by something else. */ placed: boolean }) {
  const [name, about] = modelNames[row.model];
  return (
    <tr>
      <th scope="row">{placed && row.place !== null && `${row.place}. `}<Link to={pageOf(row, choice)}>{name}</Link><span>{about}</span></th>
      {row.verdict && <td data-label="Dom"><em className={`leader-verdict is-${row.verdict.status}`}>{verdicts[row.verdict.status]}</em><small>{row.verdict.bets !== null ? `efter ${row.verdict.bets} spel` : row.since.settled ? `${row.since.settled} av ${looks[0]} nya spel` : `kommer efter ${looks[0]} nya spel`}</small></td>}
      <td data-label="Slog sista oddset" className={row.close?.average ? tone(row.close.average) : undefined}>{percent(row.close?.average ?? null)}{row.close && row.close.bets > 0 && <><small>{`${row.close.beat} av ${row.close.bets} spel`}</small>{!row.staking && <small className="is-toned">{`ihop ${units(row.close.total)}`}</small>}</>}</td>
      <td data-label="Värde utan avgift" className={tone(row.worth.average)}>{percent(row.worth.average)}{row.worth.bets > 0 && <small>{row.worth.spread !== null && `± ${percent(row.worth.spread).replace('+', '')}, `}{row.worth.bets} spel</small>}</td>
      <td data-label="ROI" className={tone(row.roi)}>{percent(row.roi)}{row.settled > 0 && <small>{row.settled} spel{row.staking && row.staking.unstaked > 0 && `, ${row.staking.unstaked} utan insats`}</small>}{row.staking && row.staking.flat.roi !== null && <small>{`1 enhet på varje: ${percent(row.staking.flat.roi)}`}</small>}</td>
      <td data-label="Resultat" className={tone(row.profit)}>{units(row.profit)}{row.settled > 0 && <small>{row.won} av {row.settled} vunna</small>}{row.staking && row.settled > 0 && <small>{row.staking.broke ? `kassan räckte inte ${when(row.staking.broke)}` : `största fall ${odds(row.staking.fall)}\u00a0u`}</small>}</td>
      {!choice.book && <><td data-label="Unibet">{atBook(row.books.unibet)}</td><td data-label="bet365">{atBook(row.books.bet365)}</td></>}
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

/** What the figures are about when only some of the bets count. */
function chosenText({ safe, stat, book, stakes }: LeaderChoice): string {
  const about = stat || book ? `Här räknas bara spel${stat ? ` på ${leaderStats[stat].toLowerCase()}` : ''}${book ? ` hos ${bookNames[book]}` : ''}. Modeller utan sådana spel visas inte. ` : '';
  const safer = safe ? 'Bara de säkrare spelen, från de modeller som märker sina spel. Ett säkrare spel är värt mer än det kostar även om vi bara har rätt till tre fjärdedelar. ' : '';
  const staked = stakes ? 'Samma spel, men med en annan insats. Varje modell har en egen kassa som börjar på 100 enheter. ' : '';
  return `${about}${safer}${staked}Domen och placeringen gäller alla spel${stakes ? ' med 1 enhet på varje' : ''}, så de visas inte här.${about && ' Ju färre spel, desto mer avgör slumpen.'}`;
}

/** Every paper model on the same matches, measured the same way. */
export function Leaderboard(choice: LeaderChoice) {
  const { safe, stat, book, stakes } = choice;
  // Verdict and place are about all bets, so they are only there when nothing is chosen.
  const chosen = safe || stat !== null || book !== null || stakes !== null;
  const query = useLeaderboard({ safe, stat, book, stakes });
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
  // With one bookmaker chosen the columns of both are gone, and the result is that bookmaker's.
  const sorts = Object.entries(leaderSorts).filter(([key]) => !book || (key !== 'unibet' && key !== 'bet365'));
  const order: Order = { sort: isLeaderSort(wanted) && sorts.some(([key]) => key === wanted) ? wanted : null, rising: params.get('ordning') === 'stigande', onSort };
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar modellerna" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Modellerna kunde inte hämtas" detail="Försök igen om en stund." />;
  if (!data.models.length) return <section className="bet-day"><h2>Alla modeller</h2><StateNotice state="empty" title="Ingen modell har sådana spel" detail="Ta bort ett filter för att se fler." /></section>;
  const settled = data.models.some((row) => row.settled > 0);
  const { ranked, few } = order.sort ? sortLeaders(data.models, order.sort, order.rising) : { ranked: data.models, few: [] };
  const rows = (models: LeaderboardModel[]) => models.map((row) => <Row row={row} looks={data.looks} choice={choice} placed={!order.sort} key={row.model} />);
  return (
    <section className="bet-day">
      <h2>Alla modeller</h2>
      <p className="bets-trained">{chosen
        ? chosenText(choice)
        : `Siffrorna visar alla rättade spel hittills. Domen och placeringen räknar bara matcher från ${when(data.begin)}, så att alla modeller startar lika. Äldre spel syns i siffrorna men räknas inte mot de ${data.looks[0]}. Varje match och typ av spel räknas en gång. Spel som är tillagda i efterhand räknas inte.`}</p>
      {!settled && <p className="bets-trained">{safe ? 'Inget säkrare spel' : chosen ? 'Inget sådant spel' : 'Inget spel'} är rättat än. Siffrorna kommer några timmar efter de första matcherna.</p>}
      <div className="leader-sort">
        <label>Sortera på
          <select className="bet-select" value={order.sort ?? ''} onChange={(event) => onSort(isLeaderSort(event.target.value) ? event.target.value : null, false)}>
            <option value="">{chosen ? 'Ingen sortering' : 'Dom och placering'}</option>
            {sorts.map(([key, { name }]) => <option value={key} key={key}>{name}</option>)}
          </select>
        </label>
        {order.sort && <button type="button" onClick={() => onSort(order.sort, !order.rising)}>{order.rising ? <ArrowUp size={16} aria-hidden="true" /> : <ArrowDown size={16} aria-hidden="true" />}{order.rising ? 'Lägst först' : 'Högst först'}</button>}
      </div>
      <div className="bet-table bet-table--stack leaderboard">
        <table aria-label="Alla modeller">
          <thead><tr><th scope="col">Modell</th>{!chosen && <th scope="col">Dom</th>}<SortHead by="close" order={order}>Slog sista oddset</SortHead><SortHead by="worth" order={order}>Värde utan avgift</SortHead><SortHead by="roi" order={order}>ROI</SortHead><SortHead by="profit" order={order}>Resultat</SortHead>{!book && <><SortHead by="unibet" order={order}><BookMark book="unibet" /></SortHead><SortHead by="bet365" order={order}><BookMark book="bet365" /></SortHead></>}</tr></thead>
          <tbody>{rows(ranked)}</tbody>
          {few.length > 0 && <tbody><tr className="leader-few"><th scope="rowgroup" colSpan={8 - (chosen ? 1 : 0) - (book ? 2 : 0)}>Färre än {FEW} spel att räkna på<span>Här avgör slumpen, så de jämförs inte med de andra.</span></th></tr>{rows(few)}</tbody>}
        </table>
      </div>
      <p className="bets-explain"><strong>ROI</strong> är resultatet delat med {stakes ? 'allt som satsats' : 'insatsen, med lika stor insats på varje spel'}. +10 % betyder 10 kronor i vinst för varje 100 kronor som satsats.{!book && ' Under varje bolag står resultatet där och ROI där.'} Efter få spel visar ROI mest tur och otur.{stakes && ' Största fall är hur långt kassan som mest sjönk från sin högsta nivå, läst efter varje matchdag. Ju mindre, desto lugnare. Spel utan insats är de som inte fick plats när matchdagens pengar var slut.'}</p>
      <p className="bets-explain"><strong>Slog sista oddset</strong> visar hur mycket högre våra odds var än de sista, i snitt per spel. Under står hur många spel som slog det{stakes ? '. Det handlar om oddsen, så insatsen ändrar det inte.' : ' och vad allt blir ihopräknat. Jämför snittet, för summan växer med antalet spel.'} Bolagets avgift ligger kvar i det sista oddset, så plus här är inte samma sak som vinst. Har bolaget flyttat gränsen finns inget odds att jämföra med, och då räknas spelet inte med här.</p>
      <p className="bets-explain"><strong>Värde utan avgift</strong> visar vad spelet var värt enligt oddset strax före avspark, när bolagets avgift är borträknad. Över noll är bra. Det säger mer än vinst och förlust i början, eftersom turen spelar mindre roll. Avgiften är uppskattad. Har bet365 flyttat gränsen räknar vi om det nya oddset till vår gräns. ”Linor som står still” mäts mot Unibets sista odds, eftersom modellen tror att bet365:s egen lina är fel.</p>
      {!chosen && <p className="bets-explain"><strong>Domen</strong> {`sätts två gånger: efter ${data.looks[0]} och efter ${data.looks[1]} nya rättade spel. Lovande betyder att värdet säkert är över noll och att modellen gått plus. Lägg ner betyder att den säkert är för dålig. Däremellan är det oavgjort. Ingen modell stoppas automatiskt.`}</p>}
      {!chosen && <p className="bets-explain">{`Med ${data.models.length} modeller ser någon nästan alltid bra ut av ren tur. Därför är kravet hårdare än om vi bara hade en, och en modell får ingen placering förrän den har ${data.placed} nya spel med ett känt sista odds. Lovande är inte samma sak som bevisat.`}</p>}
      {settled && !stakes && <StakesByValue data={data} />}
    </section>
  );
}

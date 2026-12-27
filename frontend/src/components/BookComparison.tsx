import { useComparison } from '../data/queries';
import {
  bookNames, books, count, odds, percent, statNames, when,
  type Bookmaker, type BookPrice, type ComparedLine, type ComparedMatch, type ComparedStat, type CountStat, type CompareResponse,
} from '../domain/count-bets';
import { MatchHead } from './MatchHead';
import { StateNotice } from './StateNotice';

const sides = ['over', 'under'] as const;
const sideNames = { over: 'Över', under: 'Under' };

function Price({ price, book }: { price: BookPrice; book: Bookmaker }) {
  const value = price[book];
  if (value === null) return <>—</>;
  return price.best === book ? <b className={`is-${book}`} title="Högsta oddset">{odds(value)}</b> : <>{odds(value)}</>;
}

const teamOf = (line: ComparedLine, match: ComparedMatch) => (line.scope === 'all' ? 'Hela matchen' : (line.scope === 'home' ? match.homeTeamName : match.awayTeamName) ?? 'Laget');

/** Every line both sell, with the highest odds in the colour of the bookmaker that has it. */
function MatchLines({ match }: { match: ComparedMatch }) {
  return (
    <section className="bet-match">
      <MatchHead match={match} showDay />
      <table className="compare-lines">
        <thead>
          <tr><th rowSpan={2} scope="col">Lina</th>{sides.map((side) => <th colSpan={2} scope="colgroup" className={side === 'under' ? 'is-second' : undefined} key={side}>{sideNames[side]}</th>)}</tr>
          <tr>{sides.flatMap((side) => books.map((book) => <th scope="col" className={side === 'under' && book === 'unibet' ? 'is-second' : undefined} key={side + book}>{bookNames[book]}</th>))}</tr>
        </thead>
        <tbody>
          {match.lines.map((line) => (
            <tr key={`${line.stat}${line.scope}${line.line}`}>
              <th scope="row">{statNames[line.stat]} {line.line.toLocaleString('sv-SE')}<span>{teamOf(line, match)}</span></th>
              {sides.flatMap((side) => books.map((book) => <td className={side === 'under' && book === 'unibet' ? 'is-second' : undefined} key={side + book}><Price price={line[side]} book={book} /></td>))}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="bets-explain compare-read">Hämtat {when(match.readAt)}. Oddsen kan ha ändrats sedan dess.</p>
    </section>
  );
}

const nearest = ({ nearest: { matches, unibet, bet365, miss } }: ComparedStat) => (
  miss ? <>{`Unibet ${unibet}, bet365 ${bet365}`}<span>{`av ${matches} matcher. Fel i snitt ${count(miss.unibet)} mot ${count(miss.bet365)}`}</span></> : <>—</>
);

/** Who pays most for what, and whose odds were nearest the result. */
function WhoIsBest({ data, stat }: { data: CompareResponse; stat: CountStat | null }) {
  const rows = data.table.filter((row) => !stat || row.stat === stat).flatMap((row) => sides.filter((side) => row.sides[side].lines > 0).map((side) => ({ row, side, found: row.sides[side] })));
  return (
    <section className="bet-day">
      <h2>Vem är bäst på vad?</h2>
      <p className="bets-trained">{`Bygger på ${data.graded} av ${data.needed} matcher. ${data.graded < data.needed ? 'Det är för få för att lita på, så se det som en första bild.' : ''}`} Varje match räknas en gång, och bara när båda oddsen hämtades med högst 90 minuter emellan.</p>
      {!rows.length ? <StateNotice state="empty" title="Inga rättade matcher än" detail="Tabellen fylls på när matcher där vi har odds från båda bolagen är spelade." /> : (
        <div className="bet-table bet-table--stack">
          <table>
            <thead><tr><th>Typ av spel</th><th>Unibet högst</th><th>bet365 högst</th><th>bet365 mot Unibet</th><th>Närmast resultatet</th></tr></thead>
            <tbody>
              {rows.map(({ row, side, found }) => (
                <tr key={row.stat + side}>
                  <th scope="row">{sideNames[side]} på {statNames[row.stat].toLowerCase()}<span>{found.lines} linor i {found.matches} matcher</span></th>
                  <td data-label="Unibet högst">{found.unibet}</td><td data-label="bet365 högst">{found.bet365}</td>
                  <td data-label="bet365 mot Unibet">{percent(found.ratio)}</td>
                  <td data-label="Närmast resultatet" className="compare-nearest">{nearest(row)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="bets-explain">Högst odds betyder inte att spelet är bra, bara att det bolaget betalar mest för samma sak. Unibet säljer inte under på skott, så där finns inget att jämföra.</p>
    </section>
  );
}

export function BookComparison({ stat }: { stat: CountStat | null }) {
  const answer = useComparison();
  if (!answer.data) {
    return answer.isError ? <StateNotice state="failed" title="Jämförelsen kunde inte hämtas" detail="Försök igen om en stund." />
      : <StateNotice state="loading" title="Hämtar oddsen" detail="Det tar bara ett ögonblick." />;
  }
  const matches = answer.data.matches.map((match) => ({ ...match, lines: match.lines.filter((line) => !stat || line.stat === stat) })).filter((match) => match.lines.length > 0);
  return (
    <>
      <section className="bet-day">
        <h2>Bästa oddset på kommande matcher</h2>
        <p className="bets-trained">Samma lina hos båda bolagen. Det högsta oddset är markerat i bolagets färg.</p>
        {matches.length ? <div className="bet-grid">{matches.map((match) => <MatchLines match={match} key={match.matchKey} />)}</div>
          : <StateNotice state="empty" title="Inga matcher att jämföra just nu" detail="Oddsen hos bet365 hämtas 18 till 36 timmar före avspark." />}
      </section>
      <WhoIsBest data={answer.data} stat={stat} />
    </>
  );
}

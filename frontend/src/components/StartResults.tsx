import { Link } from 'react-router-dom';
import { closingTest, percent, statNames, units, type ClosingRecord, type ClosingStat, type CountSummary, type DailyResponse } from '../domain/count-bets';
import { ComparedBets } from './ComparedBets';
import { dailyVerdict } from './DailyBets';

const compared = (row: ClosingRecord) => row.beat + row.same + row.worse;

/** All statistics together. Every compared tip weighs the same. */
export function addRecords(rows: ClosingRecord[]) {
  const total = rows.reduce((sum, row) => sum + compared(row), 0);
  return { beat: rows.reduce((sum, row) => sum + row.beat, 0), total, gain: total ? rows.reduce((sum, row) => sum + (row.gain ?? 0) * compared(row), 0) / total : null };
}

function Beat({ rows }: { rows: ClosingRecord[] }) {
  const { beat, total, gain } = addRecords(rows);
  return <><td>{total ? `${Math.round((beat / total) * 100)} %` : '—'}{total > 0 && <span>{beat} av {total}</span>}</td><td>{percent(gain)}</td></>;
}

function Facts({ facts }: { facts: [string, string, string?][] }) {
  return <dl className="start-facts">{facts.map(([name, value, tone]) => <div key={name}><dt>{name}</dt><dd className={tone}>{value}</dd></div>)}</dl>;
}

/** One result for the whole list. */
export function DailyResults({ data }: { data: DailyResponse }) {
  const { settled, won, roi, profit, expectedEv, closed, beatClose } = data.summary;
  return (
    <section className="start-card" aria-label="Så har det gått för Dagens spel">
      <header><h2>Så har det gått: Dagens spel</h2><Link to="/spel?visa=dagens&klart=ja">Alla rättade</Link></header>
      <Facts facts={[
        ['Vunna spel', settled ? `${won} av ${settled}` : '0 rättade'], ['Resultat', percent(roi), roi === null ? undefined : roi >= 0 ? 'is-won' : 'is-lost'] as [string, string, string?],
        ['Enheter', units(profit)], ['Vår EV i snitt', percent(expectedEv)], ['Slog sista oddset', closed ? `${beatClose} av ${closed}` : '—'],
      ]} />
      <p>Varje spel sparas före match och ändras aldrig. {dailyVerdict(data)}</p>
    </section>
  );
}

/** The record of the bets the start page showed before Dagens spel, counted as on the page it leads to. first: the list has no graded bets yet. */
export function OlderResults({ books, first }: { books: [string, CountSummary][]; first: boolean }) {
  return (
    <section className="start-card" aria-label="Så har det gått för modell 218">
      <header><h2>Så har det gått: modell 218</h2><Link to="/spel?visa=rattade">Alla rättade</Link></header>
      <ComparedBets label="Modell 218 per bolag" first="Bolag" rows={books} />
      <p>Spelen på startsidan kom från modell 218 före Dagens spel.{first && ' Den nya listan började 1 januari och har inga rättade spel än.'} Andra modellers resultat finns under <Link to="/spel?visa=topplista">Alla modeller</Link>.</p>
    </section>
  );
}

export function FallingResults({ stats }: { stats: ClosingStat[] }) {
  const { beat, total, gain } = addRecords(stats);
  return (
    <section className="start-card" aria-label="Så har det gått för CLV-modellen">
      <header><h2>Så har det gått: CLV-modellen</h2><Link to="/spel?visa=stangning">Alla tips</Link></header>
      {total > 0 ? <Facts facts={[['Slog sista oddset', `${beat} av ${total}`], ['Andel', `${Math.round((beat / total) * 100)} %`], ['Bättre odds i snitt', percent(gain)]]} />
        : <p>Inget tips är jämfört med sista oddset än. Tills dess visar vi hur modellen klarade testet på gamla matcher.</p>}
      <div className="bet-table">
        <table aria-label="CLV-modellen per typ">
          <thead><tr><td />{total > 0 && <th scope="colgroup" colSpan={2}>Nya matcher</th>}<th scope="colgroup" colSpan={2}>Test på gamla</th></tr><tr><th scope="col">Typ</th>{total > 0 && <><th scope="col">Slog</th><th scope="col">I snitt</th></>}<th scope="col">Slog</th><th scope="col">I snitt</th></tr></thead>
          <tbody>
            {closingTest.map((test) => <tr key={test.stat}><th scope="row">{statNames[test.stat]}</th>{total > 0 && <Beat rows={stats.filter((row) => row.stat === test.stat)} />}<Beat rows={[test]} /></tr>)}
            <tr><th scope="row">Alla</th>{total > 0 && <Beat rows={stats} />}<Beat rows={closingTest} /></tr>
          </tbody>
        </table>
      </div>
      <p>I snitt visar hur mycket högre vårt odds var än det sista före match, även när vi hade fel. Att slå sista oddset är inte samma sak som vinst: i testet var hörntipsen värda −4,7 % när Unibets marginal räknats bort.</p>
    </section>
  );
}

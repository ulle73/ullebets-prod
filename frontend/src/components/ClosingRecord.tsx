import { Link } from 'react-router-dom';
import { before, betTitle, closingTest, matchName, odds, percent, statNames, when, type ClosingRecord, type ClosingStat, type ClosingTip, type CountStat } from '../domain/count-bets';
import { matchDetailPath } from '../domain/match-route';

const ENOUGH = 100;

function Record({ title, record, empty }: { title: string; record: ClosingRecord | undefined; empty?: string }) {
  const total = record ? record.beat + record.same + record.worse : 0;
  return (
    <div className="closing-record">
      <h4>{title}</h4>
      {!record || !total ? <p>{empty}</p> : (
        <>
          <p className="closing-record__share"><strong>{Math.round((record.beat / total) * 100)} %</strong><span>{record.beat} av {total} tips slog stängningsoddset</span></p>
          <div className="closing-record__bar" aria-hidden="true">
            {(['beat', 'same', 'worse'] as const).map((key) => <span key={key} className={`is-${key}`} style={{ flexGrow: record[key] }} />)}
          </div>
          <p>{record.beat} bättre · {record.same} samma · {record.worse} sämre. Vårt odds var {percent(record.gain)} i snitt.</p>
          {empty && total < ENOUGH && <p>För få tips för att dra slutsatser.</p>}
        </>
      )}
    </div>
  );
}

/** One card per statistic: new matches first, then the test on older ones. */
export function ClosingCards({ stats, stat = null }: { stats: ClosingStat[]; stat?: CountStat | null }) {
  return (
    <div className="closing-grid">
      {closingTest.filter((test) => !stat || test.stat === stat).map((test) => {
        const live = stats.find((row) => row.stat === test.stat);
        return (
          <section className="closing-card" key={test.stat} aria-label={`${statNames[test.stat]} mot stängningsoddset`}>
            <h3>{statNames[test.stat]}</h3>
            <Record title="Nya matcher" record={live} empty={live?.pending ? `${live.pending} tips väntar på stängningsoddset.` : 'Inga jämförda tips än.'} />
            <Record title="Test på äldre matcher" record={test} />
          </section>
        );
      })}
    </div>
  );
}

const results: Record<ClosingTip['status'], string> = { open: 'Väntar', waiting: 'Väntar', beat: 'Slog', same: 'Samma', worse: 'Sämre', missing: 'Linan togs bort' };

export function ClosingTable({ tips }: { tips: ClosingTip[] }) {
  return (
    <div className="bet-table bet-table--stack">
      <table aria-label="Tips mot stängningsoddset">
        <thead><tr><th>Tips</th><th>När</th><th>Vårt odds</th><th>Stängningsodds</th><th>Skillnad</th><th>Mot stängningen</th></tr></thead>
        <tbody>
          {tips.map((tip) => (
            <tr key={tip.id}>
              <th scope="row"><Link to={matchDetailPath(tip.matchKey)}>{betTitle(tip)}</Link><span>{matchName(tip)} · {when(tip.startTime)}</span></th>
              <td data-label="När">{before(tip.minutesBefore)}</td><td data-label="Vårt odds">{odds(tip.odds)}</td>
              <td data-label="Stängningsodds">{tip.closingOdds ? odds(tip.closingOdds) : '—'}</td>
              <td data-label="Skillnad">{percent(tip.closingOdds ? tip.odds / tip.closingOdds - 1 : null)}</td>
              <td data-label="Mot stängningen" className={tip.status === 'beat' ? 'is-won' : tip.status === 'worse' ? 'is-lost' : undefined}>{results[tip.status]}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

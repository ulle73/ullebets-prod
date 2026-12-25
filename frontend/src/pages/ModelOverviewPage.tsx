import { Link } from 'react-router-dom';
import { StateNotice } from '../components/StateNotice';
import { useCountBets } from '../data/queries';
import { groupBy, percent, stageNames, statNames, when, type CountCell } from '../domain/count-bets';

function verdict(cell: CountCell): string {
  if (cell.settled < 300) return `${cell.settled} av 300`;
  return `${cell.settled} · ${cell.low !== null && cell.low > 0 ? 'ser lovande ut' : 'ingen säker vinst'}`;
}

const rows: [string, (cell: CountCell) => string][] = [
  ['Vår EV', (cell) => percent(cell.expectedEv)],
  ['Faktiskt', (cell) => percent(cell.roi)],
  ['Slog sista oddset', (cell) => (cell.closed ? `${cell.beatClose} av ${cell.closed}` : '—')],
  ['Litar på vår statistik', (cell) => (cell.weight === null ? '—' : `${Math.round(cell.weight * 100)} %`)],
  ['Rättade spel', verdict],
];

export function ModelOverviewPage() {
  const bets = useCountBets({ stat: null, stage: 'first', status: 'pending', limit: 1 });
  const data = bets.data;
  return (
    <div className="page-stack bets-page">
      <header className="bets-header">
        <h1>Modell</h1>
        <p>Modellen tränas om varje natt på alla färdiga matcher. Här ser du om det vi tror stämmer med det som händer.</p>
      </header>
      {bets.isLoading ? <StateNotice state="loading" title="Hämtar modellen" detail="Det tar bara ett ögonblick." />
        : bets.isError || !data ? <StateNotice state="failed" title="Modellen kunde inte hämtas" detail="Försök igen om en stund." />
          : (
            <>
              <p className="bets-trained">{data.model ? `Senast tränad ${when(data.model.trainedAt)}` : 'Modellen är inte tränad än'}</p>
              <div className="model-grid">
                {groupBy(data.cells, (cell) => cell.stat).map(([stat, cells]) => (
                  <section className="bet-table" key={stat} aria-label={statNames[cells[0]!.stat]}>
                    <table>
                      <thead><tr><th scope="col">{statNames[cells[0]!.stat]}</th>{cells.map((cell) => <th scope="col" key={cell.stage}>{stageNames[cell.stage]}</th>)}</tr></thead>
                      <tbody>
                        {rows.map(([label, value]) => (
                          <tr key={label}><th scope="row">{label}</th>{cells.map((cell) => <td key={cell.stage} className={label === 'Faktiskt' && cell.roi !== null ? (cell.roi >= 0 ? 'is-won' : 'is-lost') : undefined}>{value(cell)}</td>)}</tr>
                        ))}
                      </tbody>
                    </table>
                  </section>
                ))}
              </div>
              <p className="bets-explain">”Litar på vår statistik” visar hur mycket modellen går på lagens historik. Resten går den på Unibets odds. Siffran räknas om vid varje träning. Under 300 rättade spel säger resultatet nästan ingenting. ”Slog sista oddset” ger svar snabbare: sjunker oddset efter att vi spelat är det ett bra tecken, men det räcker inte ensamt för vinst.</p>
            </>
          )}
      <details className="bets-older">
        <summary>Äldre modeller och teknik</summary>
        <nav aria-label="Äldre modeller och teknik">
          <Link to="/modell/gamla">Jämför äldre modeller</Link><Link to="/oversikt">Dagens matchups</Link><Link to="/auto">Äldre modellers spel</Link><Link to="/historik">Historik</Link>
          <Link to="/watchlist">Bevakade matcher</Link><Link to="/systemstatus">Systemstatus</Link>
        </nav>
      </details>
    </div>
  );
}

import { PageTitle } from '../components/PageTitle';
import { Link } from 'react-router-dom';
import { ClosingCards } from '../components/ClosingRecord';
import { ModelChoice } from '../components/ModelChoice';
import { useModelChoice } from '../components/useModelChoice';
import { ProofPanel } from '../components/ProofPanel';
import { StateNotice } from '../components/StateNotice';
import { useCountBets } from '../data/queries';
import { groupBy, modelNames, modelOrder, percent, stageNames, statNames, strengthNames, units, when, type CountCell, type CountComparison, type CountSummary, type Strength } from '../domain/count-bets';

function verdict(cell: CountCell): string {
  if (cell.settled < 300) return `${cell.settled} av 300`;
  return `${cell.settled} · ${cell.low !== null && cell.low > 0 ? 'ser lovande ut' : 'ingen säker vinst'}`;
}

const share = (weight: number | null | undefined) => (weight == null ? '—' : `${Math.round(weight * 100)} %`);

function Comparison({ data }: { data: CountComparison }) {
  return (
    <section className="bet-day">
      <h2>Vilken modell är bäst?</h2>
      <p className="bets-trained">{data.prices ? `Bara odds som båda modellerna har bedömt räknas: ${data.prices} st i ${data.matches} ${data.matches === 1 ? 'match' : 'matcher'}.` : 'Jämförelsen börjar när båda modellerna har bedömt samma odds.'}</p>
      <div className="bet-table bet-table--stack">
        <table>
          <thead><tr><th scope="col">Modell</th><th scope="col">Spel</th><th scope="col">Rättade</th><th scope="col">Vår EV</th><th scope="col">Faktiskt</th><th scope="col">Enheter</th><th scope="col">Slog sista</th></tr></thead>
          <tbody>{[...data.models].sort((a, b) => modelOrder.indexOf(a.model) - modelOrder.indexOf(b.model)).map((row) => (
            <tr key={row.model}>
              <th scope="row">{modelNames[row.model]}</th><td data-label="Spel">{row.bets}</td><td data-label="Rättade">{row.settled}</td><td data-label="Vår EV">{percent(row.expectedEv)}</td>
              <td data-label="Faktiskt" className={row.roi === null ? undefined : row.roi >= 0 ? 'is-won' : 'is-lost'}>{percent(row.roi)}</td><td data-label="Enheter">{units(row.profit)}</td>
              <td data-label="Slog sista">{row.closed ? `${row.beatClose} av ${row.closed}` : '—'}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      <p className="bets-explain">Modell 218 väger ihop tre olika uppskattningar, använder målodds och spelar bara över på skott och skott på mål till odds 1,50–4. Därför lägger den färre spel. Båda modellerna spelar på papper, och ingen av dem har bevisat vinst än.</p>
    </section>
  );
}

function StrengthResults({ data }: { data: Record<Strength, CountSummary> }) {
  return (
    <section className="bet-day">
      <h2>Säkrare eller svaga spel?</h2>
      <p className="bets-trained">Varje spel från Modell 218 får en etikett när det läggs. Säkrare betyder att spelet är plus även om bara tre fjärdedelar av skillnaden mellan oss och Unibet är sann. Annars är det svagt.</p>
      <div className="bet-table bet-table--stack">
        <table>
          <thead><tr><th scope="col">Etikett</th><th scope="col">Spel</th><th scope="col">Rättade</th><th scope="col">Vår EV</th><th scope="col">Faktiskt</th><th scope="col">Enheter</th></tr></thead>
          <tbody>{(['safe', 'weak'] as const).map((name) => {
            const row = data[name];
            return (
              <tr key={name}>
                <th scope="row"><span className={`bet-strength is-${name}`}>{strengthNames[name]}</span></th><td data-label="Spel">{row.bets}</td><td data-label="Rättade">{row.settled}</td><td data-label="Vår EV">{percent(row.expectedEv)}</td>
                <td data-label="Faktiskt" className={row.roi === null ? undefined : row.roi >= 0 ? 'is-won' : 'is-lost'}>{percent(row.roi)}</td><td data-label="Enheter">{units(row.profit)}</td>
              </tr>
            );
          })}</tbody>
        </table>
      </div>
      <p className="bets-explain">På gamla matcher gick de svaga spelen back 11 %, men det kan ha varit otur. Därför läggs de fortfarande, så att vi ser om etiketten stämmer på nya matcher. Säkrare betyder inte säker vinst.</p>
    </section>
  );
}

export function ModelOverviewPage() {
  const [model, setModel] = useModelChoice();
  const bets = useCountBets({ stat: null, model, status: 'pending', limit: 1 });
  const data = bets.data;
  return (
    <div className="page-stack bets-page">
      <header className="bets-header">
        <PageTitle name="Modell" /><h1>Modell</h1>
        <p>Modellerna tränas om varje natt på alla färdiga matcher. Här ser du om det vi tror stämmer med det som händer.</p>
      </header>
      {bets.isLoading ? <StateNotice state="loading" title="Hämtar modellen" detail="Det tar bara ett ögonblick." />
        : bets.isError || !data ? <StateNotice state="failed" title="Modellen kunde inte hämtas" detail="Försök igen om en stund." />
          : (
            <>
              {data.comparison && <Comparison data={data.comparison} />}
              <ProofPanel proof={data.proof} />
              {data.strength && <StrengthResults data={data.strength} />}
              <ModelChoice value={model} onChange={setModel} />
              <p className="bets-trained">{data.model ? `Senast tränad ${when(data.model.trainedAt)}` : 'Modellen är inte tränad än'}</p>
              <div className="model-grid">
                {groupBy(data.cells, (cell) => cell.stat).map(([stat, cells]) => (
                  <section className="bet-table" key={stat} aria-label={statNames[cells[0]!.stat]}>
                    <table>
                      <thead><tr><th scope="col">{statNames[cells[0]!.stat]}</th><th scope="col">Vår EV</th><th scope="col">Faktiskt</th><th scope="col">Slog sista</th><th scope="col">Rättade</th></tr></thead>
                      <tbody>
                        {cells.filter((cell) => cell.stage !== '12h' || cell.bets > 0).map((cell) => (
                          <tr key={cell.stage}>
                            <th scope="row">{stageNames[cell.stage]}</th><td>{percent(cell.expectedEv)}</td>
                            <td className={cell.roi === null ? undefined : cell.roi >= 0 ? 'is-won' : 'is-lost'}>{percent(cell.roi)}</td>
                            <td>{cell.closed ? `${cell.beatClose} av ${cell.closed}` : '—'}</td><td>{verdict(cell)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    <p className="model-share">Litar på vår statistik: {share(cells.find((cell) => cell.stage === 'first')?.weight)} vid tidiga odds, {share(cells.find((cell) => cell.stage === 'last')?.weight)} vid sista oddset.</p>
                  </section>
                ))}
              </div>
              <section className="bet-day">
                <h2>CLV-modellen mot stängningsoddset</h2>
                <p className="bets-trained">En egen modell som gissar vilka odds som sjunker före avspark. Att slå stängningsoddset räcker inte för vinst, och på testets 20 nyaste matcher syntes ingen fördel. <Link to="/spel?visa=stangning">Se alla tips</Link></p>
                <ClosingCards stats={data.closing.stats} />
              </section>
              <p className="bets-explain">Varje rad är en tid före avspark då vi hämtar odds och spelar. Första oddset räknas också på raden för sin tid. ”Litar på vår statistik” visar hur mycket modellen går på lagens historik. Resten går den på Unibets odds. Siffran räknas om vid varje träning. Under 300 rättade spel säger resultatet nästan ingenting. ”Slog sista oddset” ger svar snabbare: sjunker oddset efter att vi spelat är det ett bra tecken, men det räcker inte ensamt för vinst.</p>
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

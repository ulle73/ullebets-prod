import { usePlusLines } from '../data/queries';
import { count, groupBy, percent, pick, spanNames, spans, stageNames, type CountStage, type CountStat, type OddsSpan, type PlusGroup, type PlusLine, type PlusResponse } from '../domain/count-bets';
import { BetOdds } from './BetRow';
import { MatchHead } from './MatchHead';
import { StateNotice } from './StateNotice';

const share = (value: number | null) => (value === null ? '—' : `${Math.round(value * 100)} %`);
const target = (line: PlusLine) => (line.scope === 'all' ? 'Hela matchen' : line.scope === 'home' ? line.homeTeamName : line.awayTeamName);

function Results({ data, span }: { data: PlusResponse; span: OddsSpan | null }) {
  const rows: [string, PlusGroup, boolean][] = [
    ['Alla plus-spel', data.all, span === null], ...spans.map((name): [string, PlusGroup, boolean] => [`Odds ${spanNames[name]}`, data.spans[name], span === name]),
    ['Bara huvudspelen', data.main, false],
  ];
  return (
    <div className="bet-table bet-table--stack">
      <table aria-label="Resultat per odds">
        <thead><tr><th scope="col">Odds</th><th scope="col">Spel</th><th scope="col">Rättade</th><th scope="col">Matcher</th><th scope="col">Vår chans</th><th scope="col">Träffade</th><th scope="col">Vår EV</th><th scope="col">Faktiskt</th></tr></thead>
        <tbody>
          {rows.map(([name, row, current]) => (
            <tr key={name} className={current ? 'is-current' : undefined}>
              <th scope="row">{name}</th><td data-label="Spel">{row.bets}</td><td data-label="Rättade">{row.settled}</td><td data-label="Matcher">{row.matches}</td>
              <td data-label="Vår chans">{share(row.chance)}</td><td data-label="Träffade">{share(row.settled ? row.won / row.settled : null)}</td><td data-label="Vår EV">{percent(row.expectedEv)}</td>
              <td data-label="Faktiskt" className={row.roi === null ? undefined : row.roi >= 0 ? 'is-won' : 'is-lost'}>{percent(row.roi)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function MatchLines({ lines }: { lines: PlusLine[] }) {
  return (
    <section className="bet-match">
      <MatchHead match={lines[0]!} showDay />
      <div className="bet-table bet-table--stack bet-table--inside">
        <table>
          <thead><tr><th scope="col">Spel</th><th scope="col">När</th><th scope="col">Odds</th><th scope="col">Vår chans</th><th scope="col">Vår EV</th><th scope="col">Vi trodde</th><th scope="col">Det blev</th></tr></thead>
          <tbody>
            {lines.map((line) => (
              <tr key={line.id}>
                <th scope="row">{pick(line)}{line.main && <em className="bet-main">Huvudspel</em>}<span>{target(line)}</span></th>
                <td data-label="När">{stageNames[line.stage]}</td><td data-label="Odds"><BetOdds bet={line} /></td><td data-label="Vår chans">{share(line.probability)}</td>
                <td data-label="Vår EV">{percent(line.ev)}</td><td data-label="Vi trodde">{count(line.expected)}</td>
                <td data-label="Det blev" className={line.status === 'won' ? 'is-won' : line.status === 'lost' ? 'is-lost' : undefined}>{line.actual === null ? 'Väntar' : `${line.actual} · ${line.status === 'won' ? 'vinst' : 'förlust'}`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

/** Every line 218 found worth playing. The best one of each kind is the bet that counts on the other pages. */
export function PlusLines({ stat, stage, span, settled }: { stat: CountStat | null; stage: CountStage | null; span: OddsSpan | null; settled: boolean }) {
  const query = usePlusLines({ stat, stage, odds: span, status: settled ? 'settled' : 'pending', limit: 200 });
  const data = query.data;
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar plus-spelen" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Plus-spelen kunde inte hämtas" detail="Försök igen om en stund." />;
  return (
    <>
      <section className="bet-day">
        <h2>Alla plus-spel</h2>
        <p className="bets-trained">Alla linor som Modell 218 tycker är plus, inte bara den bästa: över på skott och skott på mål till odds 1,50–4. Huvudspelen är de som räknas på övriga sidor.</p>
        <Results data={data} span={span} />
        <p className="bets-explain">Stämmer modellen ska Träffade ligga nära Vår chans. Linor i samma match vinner och förlorar ofta ihop, så titta på antalet matcher och inte antalet spel. Något oddsspann ser alltid bra ut av ren tur. Lita på det först när det håller på nya matcher.</p>
      </section>
      {!data.lines.length ? <StateNotice state="empty" title={settled ? 'Inga rättade plus-spel här än' : 'Inga kommande plus-spel här just nu'} detail={settled ? 'De rättas några timmar efter matchen.' : 'De dyker upp när modellen har räknat på nya odds.'} />
        : groupBy(data.lines, (line) => line.matchKey).map(([key, lines]) => <MatchLines lines={lines} key={key} />)}
      {data.hasMore && <p className="bets-trained">Här visas de 200 första. Välj odds, tid eller typ för att se resten.</p>}
    </>
  );
}

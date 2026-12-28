import { useLineupBets } from '../data/queries';
import { dayName, groupBy, percent, units, type CountStat, type CountSummary, type LineupBet } from '../domain/count-bets';
import { BetGroup } from './BetRow';
import { BetTiles } from './BetTiles';
import { MatchHead } from './MatchHead';
import { ResultCurve } from './ResultCurve';
import { StateNotice } from './StateNotice';

const sides = ['home', 'away'] as const;

/** What the line-ups changed, and who of the regulars is missing. */
function Elevens({ bet }: { bet: LineupBet }) {
  const name = { home: bet.homeTeamName ?? 'Hemmalaget', away: bet.awayTeamName ?? 'Bortalaget' };
  return (
    <div className="lineup-notes">
      <p className="bet-row__note">Elvorna ändrade: {sides.map((side) => `${name[side]} ${percent(bet.change[side])}`).join(', ')}. {bet.same218 ? 'Modell 218 tog samma spel utan elvorna.' : 'Modell 218 tog inte det här spelet utan elvorna.'}</p>
      {sides.filter((side) => bet.absent[side].length > 0).map((side) => <p className="bet-row__note" key={side}>Startar inte för {name[side]}: {bet.absent[side].join(', ')}.</p>)}
    </div>
  );
}

function Compared({ rows }: { rows: [string, CountSummary][] }) {
  return (
    <div className="bet-table bet-table--stack">
      <table aria-label="Med och utan startelvor">
        <thead><tr><th scope="col">Modell</th><th scope="col">Spel</th><th scope="col">Rättade</th><th scope="col">Vunna</th><th scope="col">Resultat</th></tr></thead>
        <tbody>
          {rows.map(([name, row]) => (
            <tr key={name}>
              <th scope="row">{name}</th><td data-label="Spel">{row.bets}</td><td data-label="Rättade">{row.settled}</td><td data-label="Vunna">{row.settled ? row.won : '—'}</td>
              <td data-label="Resultat" className={row.roi === null ? undefined : row.roi >= 0 ? 'is-won' : 'is-lost'}>{row.roi === null ? '—' : `${units(row.profit)} (${percent(row.roi)})`}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** 218 with the line-ups, a model of its own. It failed on old matches and says so. */
export function LineupBets({ stat, settled }: { stat: CountStat | null; settled: boolean }) {
  const query = useLineupBets({ stat, status: settled ? 'settled' : 'pending', limit: 200 });
  const data = query.data;
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar spelen" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." />;
  return (
    <>
      <section className="bet-day">
        <h2>Med startelvor</h2>
        <p className="bets-trained">Ett experiment. Modell 218 får veta vilka som startar, och hur lagens skott brukar ändras när varje spelare är med. Den spelar 1 enhet på papper på Unibets odds, men först när båda startelvorna är släppta, ungefär en timme före avspark.</p>
        <p className="bets-trained"><strong>Idén klarade inte testet på gamla matcher.</strong> Vi låter den spela för att se om det ändras när den har fler matcher att lära av.</p>
        <BetTiles data={data} stage={null} />
        <p className="bets-trained">{`${data.matches} ${data.matches === 1 ? 'match' : 'matcher'} bedömda, ${data.summary.settled} av ${data.needed} spel rättade.${data.unknown ? ` ${data.unknown} matcher hoppades över, för att något saknades: för få tidigare elvor eller målodds.` : ''}`}</p>
        {data.curve.length >= 5 && <ResultCurve points={data.curve} />}
        {data.matches > 0 && <Compared rows={[['Med startelvor', data.summary], ['Modell 218 på samma odds', data.with218]]} />}
      </section>
      {!data.bets.length ? <StateNotice state="empty" title={settled ? 'Inga rättade spel än' : 'Inga kommande spel just nu'} detail={settled ? 'Spelen rättas några timmar efter matchen.' : 'Ett spel dyker upp tidigast när startelvorna är klara, ungefär en timme före avspark.'} />
        : groupBy(data.bets, (bet) => dayName(bet.startTime)).map(([day, rows]) => (
          <section className="bet-day" key={day}>
            <h2>{day}</h2>
            <div className="bet-grid">{groupBy(rows, (bet) => bet.matchKey).map(([key, bets]) => (
              <section className="bet-match" key={key}><MatchHead match={bets[0]!} />{bets.map((bet) => <div key={bet.id}><BetGroup bets={[bet]} /><Elevens bet={bet} /></div>)}</section>
            ))}</div>
          </section>
        ))}
      <p className="bets-explain">Vi jämför elvan med hur ofta varje spelare brukar starta. Ett lag som ställer upp som vanligt ändrar därför ingenting. Tabellen jämför med modell 218 på samma matcher och samma odds, så skillnaden är bara vad elvorna gav.</p>
    </>
  );
}

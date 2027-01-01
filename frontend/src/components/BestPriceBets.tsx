import { useBestPrice } from '../data/queries';
import { bookNames, dayName, groupBy, odds, percent, type BestPriceBet, type CountStat } from '../domain/count-bets';
import type { StakeChoice } from '../domain/stake-rules';
import { BetGroup } from './BetRow';
import { BetTiles } from './BetTiles';
import { BookMark } from './BookColumns';
import { ComparedBets } from './ComparedBets';
import { MatchHead } from './MatchHead';
import { ResultCurve } from './ResultCurve';
import { StateNotice } from './StateNotice';

/** Where the bet was made and what the other bookmaker paid for it. */
function Where({ bet }: { bet: BestPriceBet }) {
  const other = bookNames[bet.book === 'unibet' ? 'bet365' : 'unibet'];
  const more = bet.otherOdds === null ? null : bet.odds / bet.otherOdds - 1;
  return (
    <div className="lineup-notes">
      <p className="bet-row__note"><BookMark book={bet.book} /> betalar {odds(bet.odds)}. {bet.otherOdds === null || more === null ? `${other} har inte det här spelet.`
        : more > 0 ? `${other} betalar ${odds(bet.otherOdds)}, så vi får ${percent(more).replace('+', '')} mer.` : `${other} betalar lika mycket.`}</p>
      {bet.placedLate && <p className="bet-row__note">Tillagt i efterhand, på oddsen vi hade sparat då.</p>}
    </div>
  );
}

/** 218 with the choice between two bookmakers, a model of its own. */
export function BestPriceBets({ stat, settled, stakes }: { stat: CountStat | null; settled: boolean; stakes: StakeChoice | null }) {
  const query = useBestPrice({ stat, status: settled ? 'settled' : 'pending', limit: 200, stakes });
  const data = query.data;
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar spelen" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." />;
  const judged = data.summary.settled - data.late.settled;
  return (
    <>
      <section className="bet-day">
        <h2>Bästa pris</h2>
        <p className="bets-trained">Modell 218 får välja bolag. Den räknar ut chansen en gång och spelar 1 enhet på papper hos det av Unibet och bet365 som betalar mest, dagen före matchen. Högst ett spel på skott och ett på skott på mål i varje match.</p>
        <BetTiles data={data} stage={null} />
        <p className="bets-trained">{`${data.matches} ${data.matches === 1 ? 'match' : 'matcher'} bedömda, ${judged} av ${data.needed} spel rättade. ${judged < data.needed ? 'Modellen är inte bevisad, och det är för få spel för att lita på siffrorna.' : ''}`}</p>
        {data.late.bets > 0 && <p className="bets-trained">{`${data.late.bets} av spelen är tillagda i efterhand på sparade odds. De syns i siffrorna men räknas inte när modellen bedöms.`}</p>}
        {data.curve.length >= 5 && <ResultCurve points={data.curve} />}
        {data.summary.bets > 0 && <ComparedBets label="Vad bästa pris gav" first="Var" rows={[['Hos Unibet', data.books.unibet], ['Hos bet365', data.books.bet365],
          ['Spel som båda har, till bästa odds', data.sameBets.best], ['Samma spel hos det andra bolaget', data.sameBets.other]]} />}
        {data.sameBets.gain !== null && <p className="bets-trained">{`På spelen som båda har var bästa oddset i snitt ${percent(data.sameBets.gain)} mot det andra bolagets.`}</p>}
      </section>
      {!data.bets.length ? <StateNotice state="empty" title={settled ? 'Inga rättade spel än' : 'Inga kommande spel just nu'} detail={settled ? 'Spelen rättas några timmar efter matchen.' : 'Ett spel dyker upp dagen före matchen, när vi har läst odds hos båda bolagen samtidigt.'} />
        : groupBy(data.bets, (bet) => dayName(bet.startTime)).map(([day, rows]) => (
          <section className="bet-day" key={day}>
            <h2>{day}</h2>
            <div className="bet-grid">{groupBy(rows, (bet) => bet.matchKey).map(([key, bets]) => (
              <section className="bet-match" key={key}><MatchHead match={bets[0]!} />{bets.map((bet) => <div key={bet.id}><BetGroup bets={[bet]} /><Where bet={bet} /></div>)}</section>
            ))}</div>
          </section>
        ))}
      <p className="bets-explain">Unibet säljer inte under på skott, så under går bara att spela på bet365. De två sista raderna i tabellen har samma spel och samma vinster, så skillnaden är bara vad det bättre oddset gav.</p>
    </>
  );
}

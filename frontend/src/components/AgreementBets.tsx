import { useAgreement } from '../data/queries';
import { before, bookNames, dayName, groupBy, odds, outcome, percent, pick, units, type AgreementBet, type AgreementSource, type CountStat } from '../domain/count-bets';
import type { StakeChoice } from '../domain/stake-rules';
import { BetTiles } from './BetTiles';
import { ComparedBets } from './ComparedBets';
import { LastOddsNote } from './LastOddsNote';
import { MatchHead } from './MatchHead';
import { ResultCurve } from './ResultCurve';
import { StakeCell } from './StakeNote';
import { StateNotice } from './StateNotice';

const sources: Record<AgreementSource, string> = {
  average_218: 'Modell 218', bet365: '218 på bet365', bestPrice: 'Bästa pris', lineups: 'Med startelvor', conditions: 'Väder och tränare', disagreement: 'Oense bolag', pinnacle: 'Pinnacle som domare',
};
const target = (bet: AgreementBet) => (bet.scope === 'all' ? 'Hela matchen' : bet.scope === 'home' ? bet.homeTeamName : bet.awayTeamName);

function AgreedRow({ bet }: { bet: AgreementBet }) {
  const first = bet.agrees;
  return (
    <article className="bet-row" aria-label={`${pick(bet)}, ${target(bet)}`}>
      <div className="bet-row__head">
        <p><strong>{pick(bet)}</strong><span>{target(bet)} · {before(bet.minutesBefore)}</span></p>
        <span className="bet-row__odds">{odds(bet.odds)}</span>
        {bet.profit === null ? <span className="bet-badge">{bet.status === 'waiting' ? 'Väntar på rättning' : `Pappersspel hos ${bookNames[bet.book]}`}</span>
          : <span className={`bet-badge bet-badge--${bet.status}`}>{bet.status === 'won' ? 'Vinst' : 'Förlust'} {units(bet.profit)}</span>}
      </div>
      <dl className={bet.profit === null ? undefined : 'is-graded'}>
        <div className="is-ours"><dt>{sources[bet.from]}</dt><dd>{odds(bet.odds)}</dd></div>
        <div className="is-market"><dt>{sources[first.from]} tog det först</dt><dd>{odds(first.odds)}</dd></div>
        <div><dt>Vår EV</dt><dd>{percent(bet.ev)}</dd></div>
        <StakeCell stake={bet.stake} />
        {bet.profit !== null && <div><dt>Det blev</dt><dd>{outcome(bet)}</dd></div>}
      </dl>
      {(first.line !== bet.line || first.book !== bet.book) && <p className="bet-row__note">Första spelet: {bet.side === 'over' ? 'över' : 'under'} {first.line.toLocaleString('sv-SE')} hos {bookNames[first.book]}.</p>}
      <LastOddsNote bet={bet} />
    </article>
  );
}

/** Only the bets that our forecast and the comparison of bookmakers both took. */
export function AgreementBets({ stat, settled, stakes }: { stat: CountStat | null; settled: boolean; stakes: StakeChoice | null }) {
  const query = useAgreement({ stat, status: settled ? 'settled' : 'pending', limit: 200, stakes });
  const data = query.data;
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar spelen" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." />;
  return (
    <>
      <section className="bet-day">
        <h2>Två håller med</h2>
        <p className="bets-trained">Vi räknar på två olika sätt. Det ena är vår egen prognos, det andra jämför bara bolagens odds. Här spelas 1 enhet på papper först när båda har tagit samma spel, på det odds som kom sist.</p>
        <BetTiles data={data} stage={null} />
        <p className="bets-trained">{`${data.summary.settled} av ${data.needed} spel rättade. ${data.summary.settled < data.needed ? 'Modellen är inte bevisad, och det är för få spel för att lita på siffrorna.' : ''}`}</p>
        {data.curve.length >= 5 && <ResultCurve points={data.curve} />}
        {data.summary.bets > 0 && <ComparedBets label="Resultat per bolag" first="Var" rows={[['Hos Unibet', data.books.unibet], ['Hos bet365', data.books.bet365]]} />}
      </section>
      {!data.bets.length ? <StateNotice state="empty" title={settled ? 'Inga rättade spel än' : 'Inga kommande spel just nu'} detail={settled ? 'Spelen rättas några timmar efter matchen.' : 'Det är ovanligt att båda sätten tar samma spel, så här blir det få.'} />
        : groupBy(data.bets, (bet) => dayName(bet.startTime)).map(([day, rows]) => (
          <section className="bet-day" key={day}>
            <h2>{day}</h2>
            <div className="bet-grid">{groupBy(rows, (bet) => bet.matchKey).map(([key, bets]) => (
              <section className="bet-match" key={key}><MatchHead match={bets[0]!} hasPage={!bets[0]!.cornerLeague} />{bets.map((bet) => <div className="bet-group" key={bet.id}><AgreedRow bet={bet} /></div>)}</section>
            ))}</div>
          </section>
        ))}
      <p className="bets-explain">Gränsen och bolaget får skilja mellan de två spelen, men de måste tro på samma lag och samma sida. Har någon av dem spelat på andra sidan blir det inget spel. Spelen finns redan hos de andra modellerna, så lägg inte ihop resultaten.</p>
    </>
  );
}

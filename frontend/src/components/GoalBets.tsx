import { useGoalBets } from '../data/queries';
import { before, dayName, goalOutcome, goalPick, groupBy, odds, percent, units, type GoalBet } from '../domain/count-bets';
import { BetTiles } from './BetTiles';
import { ComparedBets } from './ComparedBets';
import { LastOddsNote } from './LastOddsNote';
import { MatchHead } from './MatchHead';
import { ResultCurve } from './ResultCurve';
import { StateNotice } from './StateNotice';

const kinds = { all: 'Båda lagens mål', home: 'Ett lags mål', away: 'Ett lags mål', handicap: 'Handikapp', result: 'Vem som vinner' };
const results = { won: 'Vinst', lost: 'Förlust', returned: 'Pengarna tillbaka' };
/** A quarter line is two half bets, and on a whole line the money can come back. */
function lineNote(bet: GoalBet): string | null {
  if (bet.scope === 'result') return null;
  if (bet.line % 1 === 0) return bet.scope === 'handicap' && bet.line === 0 ? 'Vid oavgjort får man pengarna tillbaka.' : 'Hamnar det precis på gränsen får man pengarna tillbaka.';
  return bet.line % 0.5 === 0 ? null : 'Halva insatsen ligger på gränsen under och halva på gränsen över.';
}

function GoalRow({ bet }: { bet: GoalBet }) {
  const note = lineNote(bet);
  return (
    <article className="bet-row" aria-label={goalPick(bet)}>
      <div className="bet-row__head">
        <p><strong>{goalPick(bet)}</strong><span>{kinds[bet.scope]} · {before(bet.minutesBefore)}</span></p>
        <span className="bet-row__odds">{odds(bet.odds)}</span>
        {bet.status === 'open' || bet.status === 'waiting' ? <span className="bet-badge">{bet.status === 'waiting' ? 'Väntar på rättning' : 'Pappersspel hos bet365'}</span>
          : <span className={`bet-badge bet-badge--${bet.status}`}>{results[bet.status]}{bet.status !== 'returned' && ` ${units(bet.profit)}`}</span>}
      </div>
      <dl className={bet.score ? 'is-graded' : undefined}>
        <div className="is-ours"><dt>bet365 betalar</dt><dd>{odds(bet.odds)}</dd></div>
        <div className="is-market"><dt>Rätt odds enligt Pinnacle</dt><dd>{odds(bet.fairOdds)}</dd></div>
        <div><dt>Betalar för mycket</dt><dd>{percent(bet.ev)}</dd></div>
        {bet.score && <div><dt>Det blev</dt><dd>{goalOutcome(bet.score)}</dd></div>}
      </dl>
      {note && <p className="bets-trained">{note}</p>}
      <LastOddsNote bet={bet} />
      {bet.worth !== null && <p className="bet-row__note">Enligt Pinnacles sista odds var spelet värt {percent(bet.worth)}.</p>}
    </article>
  );
}

/** Bets on goals at bet365 where Pinnacle thinks the odds are too high. */
export function GoalBets({ settled }: { settled: boolean }) {
  const query = useGoalBets({ stat: null, status: settled ? 'settled' : 'pending', limit: 200 });
  const data = query.data;
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar spelen" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." />;
  return (
    <>
      <section className="bet-day">
        <h2>Mål på bet365</h2>
        <p className="bets-trained">Vi jämför bet365:s odds på mål, handikapp och vinnare med Pinnacles. Betalar bet365 minst 2 % mer än spelet är värt enligt Pinnacle spelar modellen 1 enhet på papper. Det blir högst ett spel per match.</p>
        <BetTiles data={data} stage={null} />
        <p className="bets-trained">{`${data.summary.settled} av ${data.needed} spel rättade. ${data.summary.settled < data.needed ? 'Modellen är inte bevisad, och det är för få spel för att lita på siffrorna.' : ''}`}{data.returned > 0 && ` ${data.returned} av dem gav pengarna tillbaka.`}{data.worth.average !== null && ` Enligt Pinnacles sista odds var ${data.worth.bets} av spelen värda ${percent(data.worth.average)} i snitt.`}{` ${data.judged} matcher är jämförda.`}</p>
        {data.curve.length >= 5 && <ResultCurve points={data.curve} />}
        {data.summary.bets > 0 && <ComparedBets label="Resultat för varje typ av målspel" first="Typ" rows={[['Båda lagens mål', data.markets.total], ['Ett lags mål', data.markets.team], ['Handikapp', data.markets.handicap], ['Vem som vinner', data.markets.result]]} />}
      </section>
      {!data.bets.length ? <StateNotice state="empty" title={settled ? 'Inga rättade spel än' : 'Inga kommande spel just nu'} detail={settled ? 'Spelen rättas några timmar efter matchen.' : 'Ett spel kommer när bet365 betalar mer än Pinnacle tycker är rätt.'} />
        : groupBy(data.bets, (bet) => dayName(bet.startTime)).map(([day, rows]) => (
          <section className="bet-day" key={day}>
            <h2>{day}</h2>
            <div className="bet-grid">{groupBy(rows, (bet) => bet.matchKey).map(([key, bets]) => (
              <section className="bet-match" key={key}><MatchHead match={bets[0]!} hasPage={!bets[0]!.cornerLeague} />{bets.map((bet) => <div className="bet-group" key={bet.id}><GoalRow bet={bet} /></div>)}</section>
            ))}</div>
          </section>
        ))}
      <p className="bets-explain">Testet innan vi byggde modellen pekade mot nej: bet365:s målodds var ungefär 7 % för låga i snitt, och bara ett av tio spel höll när Pinnacle lästes både före och efter. Vi följer den ändå för att se vad den ger.</p>
    </>
  );
}

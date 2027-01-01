import { useLocks } from '../data/queries';
import { before, bookNames, dayName, groupBy, odds, percent, pick, units, type CountStat, type LockBet } from '../domain/count-bets';
import type { StakeChoice } from '../domain/stake-rules';
import { BetGroup } from './BetRow';
import { BookMark } from './BookColumns';
import { ComparedBets } from './ComparedBets';
import { MatchHead } from './MatchHead';
import { MetricTile } from './MetricTile';
import { ResultCurve } from './ResultCurve';
import { StakeResult } from './StakeNote';
import { StateNotice } from './StateNotice';

/** The other side: bought, waited for, or never reached. */
function Lock({ bet }: { bet: LockBet }) {
  const { lock, needs, alone, profit } = bet;
  return (
    <div className="lineup-notes">
      <p className="bet-row__note">Första spelet hos <BookMark book={bet.book} />.</p>
      {lock && <p className="bet-row__note"><strong>Vinsten är låst.</strong> {`${pick({ ...bet, side: lock.side, line: lock.line })} hos ${bookNames[lock.book]} till ${odds(lock.odds)}, insats ${odds(lock.stake)} u, ${before(lock.minutesBefore)}. Ger minst ${units(lock.profit)} vad som än händer.`}</p>}
      {needs && bet.status === 'open' && <p className="bet-row__note">{`Inte låst än. Låses om ${needs.side === 'over' ? 'över' : 'under'} på samma lina ger minst ${odds(needs.odds)}.`}</p>}
      {profit !== null && !lock && <p className="bet-row__note">Gick aldrig att låsa, så det första spelet fick avgöra.</p>}
      {profit !== null && lock && alone !== null && <p className="bet-row__note">{`Utan lås hade det blivit ${units(alone)}.`}</p>}
      {bet.placedLate && <p className="bet-row__note">Tillagt i efterhand, på oddsen vi hade sparat då.</p>}
    </div>
  );
}

const tone = (value?: number | null) => (value == null ? 'neutral' : value >= 0 ? 'good' : 'bad');

/** One side early and the other when the price has moved, a model of its own. */
export function LockBets({ stat, settled, stakes }: { stat: CountStat | null; settled: boolean; stakes: StakeChoice | null }) {
  const query = useLocks({ stat, status: settled ? 'settled' : 'pending', limit: 200, stakes });
  const data = query.data;
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar spelen" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." />;
  const { summary, alone, split, locked, worth } = data;
  const judged = summary.settled - data.late.settled;
  return (
    <>
      <section className="bet-day">
        <h2>Lås om oddset rör sig</h2>
        <p className="bets-trained">Ett experiment på papper. Modellen spelar 1 enhet på ena sidan tidigt. Det är ett vanligt spel som kan förlora. Stiger oddset på andra sidan tillräckligt hos Unibet eller bet365 spelar den även den sidan. Först då är vinsten låst.</p>
        <p className="bets-trained"><strong>Idén är inte bevisad.</strong> På gamla matcher gick ungefär vart sjätte spel på skott på mål att låsa, men alla spel tillsammans gick inte plus.</p>
        <section className="metric-tile-grid metric-tile-grid--4" aria-label="Resultat för valda spel">
          <MetricTile label="Låsta spel" value={split ? units(split.locked.profit) : `${locked.bets} av ${summary.bets}`} tone={tone(split?.locked.profit)} detail={`${locked.bets} av ${summary.bets} spel är låsta, ${locked.settled} av dem rättade`} />
          <MetricTile label="Olåsta spel" value={units(split?.unlocked.profit ?? null)} tone={tone(split?.unlocked.profit)} detail={split?.unlocked.settled ? `${split.unlocked.won} av ${split.unlocked.settled} vunna. Vanliga spel som kan förlora` : 'Vanliga spel som kan förlora'} />
          <MetricTile label="Alla spel tillsammans" value={units(summary.profit)} tone={tone(summary.profit)} detail={summary.settled ? `${summary.settled} rättade, med och utan lås` : 'Kommer efter första rättningen'} />
          <MetricTile label="Värde enligt sista oddset" value={percent(worth.locked)} tone={tone(worth.locked)} detail={worth.locked === null ? 'Visas när spel har rättats' : `${worth.bets} spel. ${percent(worth.alone)} utan lås`} />
        </section>
        {data.staking && <StakeResult staking={data.staking} />}
        <p className="bets-trained">{`${judged} av ${data.needed} spel rättade innan vi dömer modellen.`}</p>
        {data.late.bets > 0 && <p className="bets-trained">{`${data.late.bets} av spelen är tillagda i efterhand på sparade odds. De syns i siffrorna men räknas inte när modellen bedöms.`}</p>}
        {data.curve.length >= 5 && <ResultCurve points={data.curve} />}
        {summary.bets > 0 && split && <ComparedBets label="Låsta och olåsta spel" first="Spel" rows={[['Låsta', split.locked], ['Olåsta', split.unlocked], ['Alla', summary]]} />}
        {summary.bets > 0 && <ComparedBets label="Med och utan lås" first="Samma spel" rows={[['Med lås när det går', summary], ['Utan lås', alone]]} />}
      </section>
      {!data.bets.length ? <StateNotice state="empty" title={settled ? 'Inga rättade spel än' : 'Inga kommande spel just nu'} detail={settled ? 'Spelen rättas några timmar efter matchen.' : 'Ett spel dyker upp när modell 218 tycker att ett odds är för högt på en lina som båda bolagen brukar sälja.'} />
        : groupBy(data.bets, (bet) => dayName(bet.startTime)).map(([day, rows]) => (
          <section className="bet-day" key={day}>
            <h2>{day}</h2>
            <div className="bet-grid">{groupBy(rows, (bet) => bet.matchKey).map(([key, bets]) => (
              <section className="bet-match" key={key}><MatchHead match={bets[0]!} />{bets.map((bet) => <div key={bet.id}><BetGroup bets={[bet]} /><Lock bet={bet} /></div>)}</section>
            ))}</div>
          </section>
        ))}
      <p className="bets-explain">De låsta spelen går alltid plus, för det är de som gick bra. Därför bedömer vi modellen på alla spel, även de som aldrig gick att låsa. Resultatet räknas per enhet på det första spelet. Vi säljer aldrig med förlust. Skott är inte med, eftersom nästan inget gick att låsa där på gamla matcher.</p>
    </>
  );
}

import { useLocks } from '../data/queries';
import { before, bookNames, dayName, groupBy, odds, percent, pick, units, type CountStat, type LockBet } from '../domain/count-bets';
import { BetGroup } from './BetRow';
import { BookMark } from './BookColumns';
import { ComparedBets } from './ComparedBets';
import { MatchHead } from './MatchHead';
import { MetricTile } from './MetricTile';
import { ResultCurve } from './ResultCurve';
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

/** One side early and the other when the price has moved, a model of its own. */
export function LockBets({ stat, settled }: { stat: CountStat | null; settled: boolean }) {
  const query = useLocks({ stat, status: settled ? 'settled' : 'pending', limit: 200 });
  const data = query.data;
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar spelen" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." />;
  const { summary, alone, locked, worth } = data;
  const judged = summary.settled - data.late.settled;
  return (
    <>
      <section className="bet-day">
        <h2>Lås vinsten</h2>
        <p className="bets-trained">Ett experiment på papper. Modellen spelar 1 enhet på ena sidan tidigt. Rör sig oddset åt rätt håll tar den andra sidan hos Unibet eller bet365, så att den går plus vad som än händer.</p>
        <p className="bets-trained"><strong>Idén är inte bevisad.</strong> På gamla matcher gick ungefär vart sjätte spel på skott på mål att låsa, men alla spel tillsammans gick inte plus.</p>
        <section className="metric-tile-grid metric-tile-grid--4" aria-label="Resultat för valda spel">
          <MetricTile label="Låsta spel" value={`${locked.bets} av ${summary.bets}`} detail={`${data.counts.pending} väntar på rättning eller avspark`} />
          <MetricTile label="Säker vinst per lås" value={units(locked.profit)} detail={locked.profit === null ? 'Visas efter första låset' : 'Bara de låsta. Säger inget om helheten'} />
          <MetricTile label="Alla spel tillsammans" value={units(summary.profit)} tone={summary.profit === null ? 'neutral' : summary.profit >= 0 ? 'good' : 'bad'} detail={summary.settled ? `${summary.settled} rättade, med och utan lås` : 'Kommer efter första rättningen'} />
          <MetricTile label="Värde enligt sista oddset" value={percent(worth.locked)} tone={worth.locked === null ? 'neutral' : worth.locked >= 0 ? 'good' : 'bad'} detail={worth.locked === null ? 'Visas när spel har rättats' : `${worth.bets} spel. ${percent(worth.alone)} utan lås`} />
        </section>
        <p className="bets-trained">{`${judged} av ${data.needed} spel rättade innan vi dömer modellen.`}</p>
        {data.late.bets > 0 && <p className="bets-trained">{`${data.late.bets} av spelen är tillagda i efterhand på sparade odds. De syns i siffrorna men räknas inte när modellen bedöms.`}</p>}
        {data.curve.length >= 5 && <ResultCurve points={data.curve} />}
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
      <p className="bets-explain">De låsta spelen går alltid plus, för det är de som gick bra. Därför räknar vi alla spel, även de som aldrig gick att låsa. Resultatet räknas per enhet på det första spelet. Vi säljer aldrig med förlust. Skott är inte med, eftersom nästan inget gick att låsa där på gamla matcher.</p>
    </>
  );
}

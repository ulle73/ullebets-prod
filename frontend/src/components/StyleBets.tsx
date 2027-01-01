import { useStyle } from '../data/queries';
import { dayName, groupBy } from '../domain/count-bets';
import type { StakeChoice } from '../domain/stake-rules';
import { BetGroup } from './BetRow';
import { BetTiles } from './BetTiles';
import { ComparedBets } from './ComparedBets';
import { MatchHead } from './MatchHead';
import { ResultCurve } from './ResultCurve';
import { StateNotice } from './StateNotice';

/** Two leagues 218 does not know, with a model of their own. */
export function StyleBets({ settled, stakes }: { settled: boolean; stakes: StakeChoice | null }) {
  const query = useStyle({ stat: null, status: settled ? 'settled' : 'pending', limit: 200, stakes });
  const data = query.data;
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar spelen" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." />;
  return (
    <>
      <section className="bet-day">
        <h2>Skottland och Portugal</h2>
        <p className="bets-trained">Ett försök med skott på mål i Scottish Premiership och Primeira Liga, två ligor som modell 218 inte kan. Modellen räknar på målodds och hur lagen brukar spela, och lägger sig halvvägs mellan sin egen prognos och Unibets. Den spelar 1 enhet på papper, högst ett spel per match.</p>
        <p className="bets-trained"><strong>Ingen vinst är bevisad.</strong> Det finns inga gamla odds från ligorna att testa på, så bara nya matcher räknas.</p>
        <BetTiles data={data} stage={null} />
        <p className="bets-trained">{`${data.judged} ${data.judged === 1 ? 'match' : 'matcher'} bedömda, ${data.summary.settled} av ${data.needed} spel rättade.`}</p>
        {data.curve.length >= 5 && <ResultCurve points={data.curve} />}
        {data.summary.bets > 0 && <ComparedBets label="Resultat per liga" first="Liga" rows={data.leagues.map((league) => [league.name, league])} />}
      </section>
      {!data.bets.length ? <StateNotice state="empty" title={settled ? 'Inga rättade spel än' : 'Inga kommande spel just nu'} detail={settled ? 'Spelen rättas några timmar efter matchen.' : 'De flesta matcher ger inget spel, för oddsen måste vara tydligt högre än modellen tycker att de borde vara.'} />
        : groupBy(data.bets, (bet) => dayName(bet.startTime)).map(([day, rows]) => (
          <section className="bet-day" key={day}>
            <h2>{day}</h2>
            <div className="bet-grid">{groupBy(rows, (bet) => bet.matchKey).map(([key, bets]) => (
              <section className="bet-match" key={key}><MatchHead match={bets[0]!} hasPage={false} /><BetGroup bets={bets} /></section>
            ))}</div>
          </section>
        ))}
      <p className="bets-explain">Unibet visar bara odds på över i de här ligorna. Därför syns inte hur stor avgiften är, och vi räknar med samma som i ligorna vi redan följer. Är den en annan blir spelen fel.</p>
    </>
  );
}

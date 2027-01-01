import { useConditions } from '../data/queries';
import { count, dayName, groupBy, percent, statNames, type ConditionsBet, type CountStat } from '../domain/count-bets';
import type { StakeChoice } from '../domain/stake-rules';
import { BetGroup } from './BetRow';
import { BetTiles } from './BetTiles';
import { BookMark } from './BookColumns';
import { ComparedBets } from './ComparedBets';
import { MatchHead } from './MatchHead';
import { ResultCurve } from './ResultCurve';
import { StateNotice } from './StateNotice';

const sides = ['home', 'away'] as const;

/** What the weather and a new coach changed. */
function Conditions({ bet }: { bet: ConditionsBet }) {
  const name = { home: bet.homeTeamName ?? 'Hemmalaget', away: bet.awayTeamName ?? 'Bortalaget' };
  const { weather, coach } = bet;
  const kind = statNames[bet.stat].toLowerCase();
  return (
    <div className="lineup-notes">
      <p className="bet-row__note">Spelat hos <BookMark book={bet.book} />. {bet.same218 ? 'Modell 218 tog samma spel utan att veta det här.' : 'Modell 218 tog inte det här spelet.'}</p>
      <p className="bet-row__note">{`Prognosen: ${weather.wind.toLocaleString('sv-SE', { maximumFractionDigits: 0 })} km/h vind och ${count(weather.rain)} mm regn. Vädret ändrade ${kind} ${percent(weather.change)} mot en vanlig dag där.`}</p>
      {sides.map((side) => coach[side] && <p className="bet-row__note" key={side}>{`Ny tränare i ${name[side]}: ${coach[side].name}, ${coach[side].matches} ${coach[side].matches === 1 ? 'match' : 'matcher'}.`}</p>)}
      {sides.some((side) => coach[side]) && <p className="bet-row__note">{`Tränarbytet ändrade ${kind}: ${sides.map((side) => `${name[side]} ${percent(coach.change[side])}`).join(', ')}.`}</p>}
      {bet.placedLate && <p className="bet-row__note">Tillagt i efterhand, på oddsen vi hade sparat då.</p>}
    </div>
  );
}

/** 218 with the weather and new coaches, a model of its own. */
export function ConditionsBets({ stat, settled, stakes }: { stat: CountStat | null; settled: boolean; stakes: StakeChoice | null }) {
  const query = useConditions({ stat, status: settled ? 'settled' : 'pending', limit: 200, stakes });
  const data = query.data;
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar spelen" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." />;
  const judged = data.summary.settled - data.late.settled;
  const known = data.nearer.filter((row) => row.matches > 0);
  return (
    <>
      <section className="bet-day">
        <h2>Väder och tränare</h2>
        <p className="bets-trained">Ett experiment. Modell 218 får veta vindens och regnets prognos, och om ett lag nyligen har bytt tränare. Regn ger lite fler skott och hård vind lite färre. Den spelar 1 enhet på papper hos det av Unibet och bet365 som betalar mest.</p>
        <p className="bets-trained"><strong>Idén är inte bevisad.</strong> På gamla matcher syntes ett spår, men det var för svagt för att klara vårt krav.</p>
        <BetTiles data={data} stage={null} />
        <p className="bets-trained">{`${data.matches} ${data.matches === 1 ? 'match' : 'matcher'} bedömda, ${data.newCoaches} med ny tränare. ${judged} av ${data.needed} spel rättade.`}</p>
        {data.late.bets > 0 && <p className="bets-trained">{`${data.late.bets} av spelen är tillagda i efterhand på sparade odds. De syns i siffrorna men räknas inte när modellen bedöms.`}</p>}
        {known.length > 0 && <p className="bets-trained">{`Gissade bättre än modell 218: ${known.map((row) => `${statNames[row.stat].toLowerCase()} i ${row.better} av ${row.matches} matcher`).join(', ')}. Hälften är slump.`}</p>}
        {data.curve.length >= 5 && <ResultCurve points={data.curve} />}
        {data.matches > 0 && <ComparedBets label="Med och utan väder och tränare" first="Modell" rows={[['Med väder och tränare', data.summary], ['Modell 218 på samma odds', data.with218]]} />}
      </section>
      {!data.bets.length ? <StateNotice state="empty" title={settled ? 'Inga rättade spel än' : 'Inga kommande spel just nu'} detail={settled ? 'Spelen rättas några timmar efter matchen.' : 'Ett spel dyker upp dagen före matchen, när vi har läst odds hos båda bolagen och hämtat prognosen.'} />
        : groupBy(data.bets, (bet) => dayName(bet.startTime)).map(([day, rows]) => (
          <section className="bet-day" key={day}>
            <h2>{day}</h2>
            <div className="bet-grid">{groupBy(rows, (bet) => bet.matchKey).map(([key, bets]) => (
              <section className="bet-match" key={key}><MatchHead match={bets[0]!} />{bets.map((bet) => <div key={bet.id}><BetGroup bets={[bet]} /><Conditions bet={bet} /></div>)}</section>
            ))}</div>
          </section>
        ))}
      <p className="bets-explain">Tabellen jämför med modell 218 på samma matcher och samma odds, så skillnaden är bara vad vädret och tränarna gav. Hörnor räknas med när vi mäter vem som gissar bäst, men modellen spelar inte på dem.</p>
    </>
  );
}

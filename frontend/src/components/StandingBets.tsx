import { useStanding } from '../data/queries';
import { before, count, dayName, groupBy, odds, outcome, percent, pick, units, type CountStat, type StandingBet } from '../domain/count-bets';
import type { StakeChoice } from '../domain/stake-rules';
import { BetTiles } from './BetTiles';
import { ComparedBets } from './ComparedBets';
import { MatchHead } from './MatchHead';
import { ResultCurve } from './ResultCurve';
import { StakeCell } from './StakeNote';
import { StateNotice } from './StateNotice';

const target = (bet: StandingBet) => (bet.scope === 'all' ? 'Hela matchen' : bet.scope === 'home' ? bet.homeTeamName : bet.awayTeamName);
const goals = (value: StandingBet['goalsNow']) => [value.home, value.away].map((n) => n.toLocaleString('sv-SE', { minimumFractionDigits: 1, maximumFractionDigits: 2 })).join('–');
const stood = (hours: number) => (hours < 1 ? 'mindre än en timme' : `${Math.round(hours)} ${Math.round(hours) === 1 ? 'timme' : 'timmar'}`);

function StandingRow({ bet }: { bet: StandingBet }) {
  return (
    <article className="bet-row" aria-label={`${pick(bet)}, ${target(bet)}`}>
      <div className="bet-row__head">
        <p><strong>{pick(bet)}</strong><span>{target(bet)} · {before(bet.minutesBefore)}</span></p>
        <span className="bet-row__odds">{odds(bet.odds)}</span>
        {bet.profit === null ? <span className="bet-badge">{bet.status === 'waiting' ? 'Väntar på rättning' : 'Pappersspel hos bet365'}</span>
          : <span className={`bet-badge bet-badge--${bet.status}`}>{bet.status === 'won' ? 'Vinst' : 'Förlust'} {units(bet.profit)}</span>}
      </div>
      <dl className={bet.profit === null ? undefined : 'is-graded'}>
        <div className="is-ours"><dt>Borde vara nu</dt><dd>{count(bet.expected)}</dd></div>
        <div className="is-market"><dt>bet365 räknar med</dt><dd>{count(bet.marketExpected)}</dd></div>
        <div><dt>Vår EV</dt><dd>{percent(bet.ev)}</dd></div>
        <StakeCell stake={bet.stake} />
        {bet.profit !== null && <div><dt>Det blev</dt><dd>{outcome(bet)}</dd></div>}
      </dl>
      <p className="bets-trained">{`Linan har stått still i ${stood(bet.stoodHours)}. Väntade mål gick från ${goals(bet.goalsBefore)} till ${goals(bet.goalsNow)}.`}{bet.worth !== null && ` Enligt Unibets sista odds var spelet värt ${percent(bet.worth)}.`}</p>
    </article>
  );
}

/** Bets on bet365's lines that did not follow when its own goal odds moved. */
export function StandingBets({ stat, settled, stakes }: { stat: CountStat | null; settled: boolean; stakes: StakeChoice | null }) {
  const query = useStanding({ stat, status: settled ? 'settled' : 'pending', limit: 200, stakes });
  const data = query.data;
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar spelen" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." />;
  return (
    <>
      <section className="bet-day">
        <h2>Linor som står still</h2>
        <p className="bets-trained">När bet365 ändrar sina målodds ändrar de sällan skott, skott på mål och hörnor. Då kan den gamla linan vara fel. Modellen räknar om den efter de nya måloddsen och spelar 1 enhet på papper om det blir minst 2 % värde.</p>
        <BetTiles data={data} stage="last" />
        <p className="bets-trained">{`${data.summary.settled} av ${data.needed} spel rättade. ${data.summary.settled < data.needed ? 'Modellen är inte bevisad, och det är för få spel för att lita på siffrorna.' : ''}`}{data.worth.average !== null && ` Enligt Unibets sista odds var ${data.worth.bets} av spelen värda ${percent(data.worth.average)} i snitt.`}</p>
        {data.curve.length >= 5 && <ResultCurve points={data.curve} />}
        {data.summary.bets > 0 && <ComparedBets label="Resultat för över och under" first="Sida" rows={[['Över', data.sides.over], ['Under', data.sides.under]]} />}
      </section>
      {!data.bets.length ? <StateNotice state="empty" title={settled ? 'Inga rättade spel än' : 'Inga kommande spel just nu'} detail={settled ? 'Spelen rättas några timmar efter matchen.' : 'Ett spel kommer när måloddsen har rört sig tydligt och linan står kvar.'} />
        : groupBy(data.bets, (bet) => dayName(bet.startTime)).map(([day, rows]) => (
          <section className="bet-day" key={day}>
            <h2>{day}</h2>
            <div className="bet-grid">{groupBy(rows, (bet) => bet.matchKey).map(([key, bets]) => (
              <section className="bet-match" key={key}><MatchHead match={bets[0]!} />{bets.map((bet) => <div className="bet-group" key={bet.id}><StandingRow bet={bet} /></div>)}</section>
            ))}</div>
          </section>
        ))}
      <p className="bets-explain">På gamla matcher gick samma regel plus, men det var bara 126 spel och kan vara tur. Oddsen kan också ändras innan du hinner spela, och bet365 kan begränsa konton som bara tar gamla linor.</p>
    </>
  );
}

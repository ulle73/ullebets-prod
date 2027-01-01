import { useGoalBets } from '../data/queries';
import { before, count, dayName, goalOutcome, goalPick, groupBy, halfNames, odds, percent, units, type GoalBet } from '../domain/count-bets';
import { BetTiles } from './BetTiles';
import { ComparedBets } from './ComparedBets';
import { LastOddsNote } from './LastOddsNote';
import { MatchHead } from './MatchHead';
import { ResultCurve } from './ResultCurve';
import { StateNotice } from './StateNotice';

const kinds = { all: 'Hela matchen', half: 'Första halvlek', home: 'Ett lag', away: 'Ett lag', handicap: 'Handikapp', result: 'Vem som vinner' };
const marketNames = { half: 'Första halvlek', second: 'Andra halvlek', handicap: 'Handikapp', result: 'Vem som vinner' };
const results = { won: 'Vinst', lost: 'Förlust', returned: 'Pengarna tillbaka' };
/** A quarter line is two half bets, and on a whole line the money can come back. */
function lineNote(bet: GoalBet): string | null {
  if (bet.scope === 'result') return null;
  if (bet.line % 1 === 0) return bet.scope === 'handicap' && bet.line === 0 ? (bet.stat === 'cornerKicks' ? 'Får lagen lika många hörnor får man pengarna tillbaka.' : 'Vid oavgjort får man pengarna tillbaka.') : 'Hamnar det precis på gränsen får man pengarna tillbaka.';
  return bet.line % 0.5 === 0 ? null : 'Halva insatsen ligger på gränsen under och halva på gränsen över.';
}

const stake = (value: number) => `${value.toLocaleString('sv-SE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} u`;
const whole = (share: number) => `${Math.round(share * 100)} %`;

/** What the two sources say, and what the model makes of them. */
function cornersNote({ corners, half, scope }: GoalBet): string | null {
  if (!corners) return null;
  if (half && corners.half !== undefined) {
    const who = scope === 'all' ? 'Modellen räknar med' : 'För laget räknar modellen med';
    return `${who} ${count(corners.half)} hörnor i ${halfNames[half].toLowerCase()} av ${count(corners.both)} i hela matchen.${corners.ours === null ? ' Ett av lagen spelar en match till innan, så lagens form räknas inte med här.' : ` Pinnacles odds säger ${count(corners.pinnacle)} i hela matchen och lagens form ${count(corners.ours)}.`}`;
  }
  if (corners.ours === null) return `Pinnacles odds säger ${count(corners.pinnacle)} hörnor. Ett av lagen spelar en match till innan, så lagens form räknas inte med här.`;
  return `Pinnacles odds säger ${count(corners.pinnacle)} hörnor och lagens form ${count(corners.ours)}. Modellen räknar med ${count(corners.both)}.`;
}

const shotsNote = ({ shots, stat }: GoalBet) => (shots ? `bet365:s egna odds säger ${count(shots.bet365)} ${stat === 'shotsOnGoal' ? 'skott på mål' : 'skott'} och vår uträkning av lagen ${count(shots.ours)}. Modellen räknar med ${count(shots.both)}.` : null);

const counts = { goals: 'Det blev', cornerKicks: 'Hörnor', totalShots: 'Skott', shotsOnGoal: 'Skott på mål' };
function GoalRow({ bet }: { bet: GoalBet }) {
  const note = lineNote(bet), counted = cornersNote(bet) ?? shotsNote(bet);
  return (
    <article className="bet-row" aria-label={goalPick(bet)}>
      <div className="bet-row__head">
        <p><strong>{goalPick(bet)}</strong><span>{bet.half ? halfNames[bet.half] : kinds[bet.scope]} · {before(bet.minutesBefore)}</span></p>
        <span className="bet-row__odds">{odds(bet.odds)}</span>
        {bet.status === 'open' || bet.status === 'waiting' ? <span className="bet-badge">{bet.status === 'waiting' ? 'Väntar på rättning' : 'Pappersspel hos bet365'}</span>
          : <span className={`bet-badge bet-badge--${bet.status}`}>{results[bet.status]}{bet.status !== 'returned' && ` ${units(bet.profit)}`}</span>}
      </div>
      <dl className={bet.score ? 'is-graded' : undefined}>
        <div className="is-ours"><dt>bet365 betalar</dt><dd>{odds(bet.odds)}</dd></div>
        <div className="is-market"><dt>Rätt odds enligt {bet.stake || bet.corners || bet.shots ? 'modellen' : 'Pinnacle'}</dt><dd>{odds(bet.fairOdds)}</dd></div>
        <div><dt>Betalar för mycket</dt><dd>{percent(bet.ev)}</dd></div>
        {bet.stake && <div><dt>Insats</dt><dd>{stake(bet.stake)}</dd></div>}
        {bet.score && <div><dt>{bet.half ? 'Hörnor i halvleken' : counts[bet.stat]}</dt><dd>{goalOutcome(bet.score)}</dd></div>}
      </dl>
      {note && <p className="bets-trained">{note}</p>}
      {counted && <p className="bets-trained">{counted}</p>}
      <LastOddsNote bet={bet} />
      {bet.worth !== null && <p className="bet-row__note">Enligt {bet.shots ? 'bet365:s sista odds, utan avgiften,' : 'Pinnacles sista odds'} var spelet värt {percent(bet.worth)}.</p>}
    </article>
  );
}

const texts: Record<'goals' | 'asian' | 'lines' | 'adaptive' | 'fresh' | 'parts' | 'form' | 'halves' | 'shots' | 'targets', { title: string; sold: string; table: string; total: string; team: string; test: string; rule?: string }> = {
  goals: {
    title: 'Mål på bet365', sold: 'mål, handikapp och vinnare', table: 'Resultat för varje typ av målspel', total: 'Båda lagens mål', team: 'Ett lags mål',
    test: 'Testet innan vi byggde modellen pekade mot nej: bet365:s målodds var ungefär 7 % för låga i snitt, och bara ett av tio spel höll när Pinnacle lästes både före och efter. Oddsen vi läser från bet365 är dessutom ofta gamla nära avspark, så spelen ser bättre ut än de är. ”Mål med färska odds” läser dem från ett annat håll.',
  },
  fresh: {
    title: 'Mål med färska odds', sold: 'över och under på mål', table: 'Resultat för målspelen', total: 'Båda lagens mål', team: 'Ett lags mål',
    rule: 'Vi läser bet365 och Pinnacle samtidigt från en källa där oddsen är färskare. Betalar bet365 minst 2 % mer på över eller under i mål än spelet är värt enligt Pinnacle spelar modellen 1 enhet på papper, från tre dygn till en timme före avspark. Det blir högst ett spel per match. Vi har bara ett visst antal läsningar i månaden, så alla matcher kommer inte med. bet365 läses inte en gång till nära avspark, så ”Slog sista oddset” är tomt. Det är Pinnacles sista odds som avgör.',
    test: 'I testet på 3 264 gamla matcher var 216 sådana spel värda 4,0 % mer än de kostade enligt Pinnacles sista odds, med en felmarginal på ungefär 1 procentenhet åt varje håll. Värdet krympte från augusti till december, och att spelen ger vinst är inte bevisat. Att bara spela på mål bestämdes efter att testet var läst.',
  },
  asian: {
    title: 'Asiatiska hörnor', sold: 'asiatiska hörnor', table: 'Resultat för varje typ av hörnspel', total: 'Hela matchen', team: 'Ett lags hörnor',
    test: 'Testet innan vi byggde modellen pekade mot ja, men på bara 18 spel. Pinnacle ändrar sällan sina hörnodds, så deras sista odds säger inte så mycket. Det är resultaten som avgör.',
  },
  lines: {
    title: 'Alla hörnlinor', sold: 'alla vanliga hörnlinor i matchen och på ett lags hörnor', table: 'Resultat för varje typ av hörnspel', total: 'Hela matchen', team: 'Ett lags hörnor',
    test: 'I testet innan vi byggde modellen gav 630 spel på bet365:s gamla linor +4,6 %, men felmarginalen var lika stor. Pinnacle visste mer om hörnor än bet365. Att spelen ger vinst är inte bevisat.',
  },
  parts: {
    title: 'Flera hörnspel', sold: 'hörnor i matchen och på ett lags hörnor', table: 'Resultat för varje typ av hörnspel', total: 'Hela matchen', team: 'Ett lags hörnor',
    rule: 'Betalar bet365 minst 2 % mer än spelet är värt enligt Pinnacle spelar modellen 1 enhet på papper. Den kan ta ett spel på matchens hörnor, ett på hemmalagets och ett på bortalagets, alltså högst tre per match. Båda bolagen läses samtidigt, från tre dygn till en timme före avspark. Vi har bara ett visst antal läsningar i månaden, så alla matcher kommer inte med. ”Slog sista oddset” saknas för många spel på ett lags hörnor.',
    test: 'I testet på 2 579 gamla matcher gav de extra spelen +3,4 %, men felmarginalen var 4,5 procentenheter åt varje håll. Resultatet svängde mer mellan månaderna än slumpen brukar ge, och vi vet inte varför. Spel i samma match vinner och förlorar ofta ihop. Många av spelen är desamma som i ”Alla hörnlinor”, så två plusresultat är inte två bevis. Att spelen ger vinst är inte bevisat.',
  },
  form: {
    title: 'Hörnor med lagform', sold: 'hörnor i matchen och på ett lags hörnor', table: 'Resultat för varje typ av hörnspel', total: 'Hela matchen', team: 'Ett lags hörnor',
    rule: 'Modellen väger ihop två saker: hur många hörnor Pinnacles odds säger, och vår egen uträkning av hur lagen har spelat. Betalar bet365 minst 2 % mer än spelet då är värt spelar den 1 enhet på papper. Den kan ta ett spel på matchens hörnor, ett på hemmalagets och ett på bortalagets, alltså högst tre per match, från tre dygn till en timme före avspark. Den räknar bara matcher från 1 januari 2027, i 18 ligor. Vi har bara ett visst antal läsningar i månaden, så alla matcher kommer inte med.',
    test: 'I testet på gamla matcher gav 3 764 spel +6,9 %, med en felmarginal på 2,8 procentenheter åt varje håll. Vår egen uträkning hjälpte mindre i november och december än i augusti till oktober. Många av spelen är desamma som i ”Flera hörnspel” och ”Alla hörnlinor”, så flera plusresultat är inte flera bevis. Ett eget test på nya matcher visar i slutet av februari om modellen håller. Att spelen ger vinst är inte bevisat.',
  },
  halves: {
    title: 'Hörnor per halvlek', sold: 'hörnor i varje halvlek', table: 'Resultat för varje halvlek', total: 'Hela matchen', team: 'Ett lags hörnor',
    rule: 'Modellen räknar först ut hörnorna i hela matchen, precis som ”Hörnor med lagform”. Sedan delar den upp dem: ungefär 47 % brukar komma i första halvlek, och har Pinnacle en egen gräns för första halvlek får den styra. Betalar bet365 minst 2 % mer än spelet då är värt spelar den 1 enhet på papper. Den kan ta ett spel på matchens hörnor, ett på hemmalagets och ett på bortalagets i varje halvlek, alltså högst sex per match, från tre dygn till en timme före avspark. Den räknar bara matcher från 1 januari 2027.',
    test: 'I testet på gamla matcher gav 1 021 spel +7,8 %, med en felmarginal på 4,7 procentenheter åt varje håll. Bortalagens hörnor gick back, och oktober gick back. Nio av tio spel låg på samma lag och samma sida som ett spel i ”Hörnor med lagform”, så räkna dem som en och samma insats. Går båda bra är det ett bevis, inte två. Ingen vi läser nära avspark säljer de här gränserna, så det finns inga sista odds att jämföra med. Det är resultaten som avgör, tidigast efter 300 spel. Att spelen ger vinst är inte bevisat.',
  },
  shots: {
    title: 'Skott med lagform', sold: 'skott', table: 'Resultat för varje typ av skottspel', total: 'Båda lagens skott', team: 'Ett lags skott',
    rule: 'Modellen väger ihop två saker, lika mycket av varje: hur många skott bet365:s egna odds säger, och vår egen uträkning av hur lagen har spelat, där Pinnacles målodds är med. Betalar bet365 minst 2 % mer än spelet då är värt spelar den 1 enhet på papper. Den kan ta ett spel på matchens skott, ett på hemmalagets och ett på bortalagets, alltså högst tre per match, från tre dygn till en timme före avspark. Spelar något av lagen en match till innan blir det inget spel. Den räknar bara matcher från 1 januari 2027, i Premier League, Championship, LaLiga, Serie A, Bundesliga och Ligue 1. Vi har bara ett visst antal läsningar i månaden, så alla matcher kommer inte med.',
    test: 'I testet på 231 gamla matcher visste vår uträkning mer om skott än bet365, och bet365 ändrade sedan sina odds åt vårt håll. 440 spel gav +22,5 %, med en felmarginal på 7,9 procentenheter åt varje håll. Så bra är modellen knappast. Själv räknade den med +6,2 %, och spelen på under gav ingenting, så det mesta ser ut som tur. Efter 100 nya matcher prövar vi om den fortfarande vet mer än bet365. Nära avspark läser vi alla gränser hos bet365, så länge läsningarna räcker. Annars ser vi bara en gräns per lag. Är det en annan än vår räknar vi om oddset till vår gräns, och det spelet är inte med i ”Slog sista oddset”. Att spelen ger vinst är inte bevisat.',
  },
  targets: {
    title: 'Skott på mål med lagform', sold: 'skott på mål', table: 'Resultat för varje typ av spel på skott på mål', total: 'Båda lagens skott på mål', team: 'Ett lags skott på mål',
    rule: 'Modellen väger ihop två saker, lika mycket av varje: hur många skott på mål bet365:s egna odds säger, och vår egen uträkning. Den är ett snitt av Modell 218 och hur lagen har spelat. I ligor där vi inte följer lagens form räknar 218 ensam. Betalar bet365 minst 2 % mer än spelet då är värt spelar den 1 enhet på papper. Den kan ta ett spel på matchens skott på mål, ett på hemmalagets och ett på bortalagets, alltså högst tre per match, från tre dygn till en timme före avspark. Den räknar bara matcher från 1 januari 2027.',
    test: 'I testet på 946 gamla matcher hos Unibet visste vår uträkning mer än oddset. Hos bet365 har vi bara sparat odds sedan 26 december. I 75 matcher gick oddsen ungefär en femtedel av vägen mot vår siffra före avspark. Bara 33 av dem var spelade, så om spelen ger vinst vet vi inte än. Modellen tar ungefär vart fjärde av de spel som 218 tar hos bet365, och tror på lägre värden. Efter 100 nya matcher prövar vi om den fortfarande vet mer än bet365. Att spelen ger vinst är inte bevisat.',
  },
  adaptive: {
    title: 'Självjusterande', sold: 'alla vanliga hörnlinor i matchen och på ett lags hörnor', table: 'Resultat för varje typ av hörnspel', total: 'Hela matchen', team: 'Ett lags hörnor',
    rule: 'Modellen lär sig av varje match hur mycket den ska lita på Pinnacle och hur mycket på bet365. Den tittar på åt vilket håll Pinnacles odds rör sig före avspark, inte på vem som vann. Betalar bet365 minst 2 % mer än modellen tycker är rätt spelar den på papper, högst ett spel per match. Insatsen är 1 enhet för varje 10 % spelet är värt, högst 3.',
    test: 'I testet på 2 579 gamla matcher gissade modellen lika bra som ”Alla hörnlinor”, inte bättre. Dess 1 095 spel gav +5,2 % med 1 enhet på varje, men felmarginalen var 3,6 procentenheter åt varje håll. De flesta spelen är desamma som i ”Alla hörnlinor”, så två plusresultat är inte två bevis. Insats efter värde gör inte ett dåligt spel bra. Att modellen ger vinst är inte bevisat.',
  },
};

/** Bets at bet365 where Pinnacle thinks the odds are too high: on goals, on Asian corners, or on every ordinary corner line. The last one again with a judge that learns, and goals again with both bookmakers read at once. parts: several corner bets a match from the same answers. form: the same with our own number for the teams weighed in. halves: that number split on the two halves. It has no last odds, so the tile about them is left out. shots: our own number for the teams weighed together with bet365's own, since Pinnacle sells no shots. targets: the same on shots on target. */
export function GoalBets({ kind, settled }: { kind: keyof typeof texts; settled: boolean }) {
  const text = texts[kind];
  const query = useGoalBets(kind, { stat: null, status: settled ? 'settled' : 'pending', limit: 200 });
  const data = query.data;
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar spelen" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." />;
  return (
    <>
      <section className="bet-day">
        <h2>{text.title}</h2>
        <p className="bets-trained">{text.rule ?? `Vi jämför bet365:s odds på ${text.sold} med Pinnacles. Betalar bet365 minst 2 % mer än spelet är värt enligt Pinnacle spelar modellen 1 enhet på papper. Det blir högst ett spel per match.`}</p>
        {data.firstRead && data.worth.bets < data.firstRead && <p className="bets-trained">{`Första svaret kommer när ${data.firstRead} spel har fått Pinnacles sista odds. Hittills har ${data.worth.bets} det.`}</p>}
        {data.learned && <p className="bets-trained">{`Just nu litar den till ${whole(data.learned.pinnacle)} på Pinnacle och ${whole(1 - data.learned.pinnacle)} på bet365. Det har den lärt sig av ${data.learned.matches.toLocaleString('sv-SE')} matcher, ${data.learned.new === 1 ? '1 av dem är ny' : `${data.learned.new.toLocaleString('sv-SE')} av dem är nya`} sedan starten. Den ändrar sig långsamt.`}</p>}
        <BetTiles data={data} stage={kind === 'halves' ? 'last' : null} />
        <p className="bets-trained">{`${data.summary.settled} av ${data.needed} spel rättade. ${data.summary.settled < data.needed ? 'Modellen är inte bevisad, och det är för få spel för att lita på siffrorna.' : ''}`}{data.returned > 0 && ` ${data.returned} av dem gav pengarna tillbaka.`}{data.worth.average !== null && ` Enligt ${kind === 'shots' || kind === 'targets' ? 'bet365:s sista odds, utan avgiften,' : 'Pinnacles sista odds'} var ${data.worth.bets} av spelen värda ${percent(data.worth.average)} i snitt.`}{` ${data.judged} matcher är jämförda.`}</p>
        {data.curve.length >= 5 && <ResultCurve points={data.curve} />}
        {data.summary.bets > 0 && <ComparedBets label={text.table} first="Typ" rows={(['total', 'team', 'half', 'second', 'handicap', 'result'] as const).flatMap((name) => (data.markets[name] ? [[name === 'total' || name === 'team' ? text[name] : marketNames[name], data.markets[name]]] : []))} />}
      </section>
      {!data.bets.length ? <StateNotice state="empty" title={settled ? 'Inga rättade spel än' : 'Inga kommande spel just nu'} detail={settled ? 'Spelen rättas några timmar efter matchen.' : `Ett spel kommer när bet365 betalar mer än ${kind === 'form' || kind === 'halves' || kind === 'shots' || kind === 'targets' ? 'modellen' : 'Pinnacle'} tycker är rätt.`} />
        : groupBy(data.bets, (bet) => dayName(bet.startTime)).map(([day, rows]) => (
          <section className="bet-day" key={day}>
            <h2>{day}</h2>
            <div className="bet-grid">{groupBy(rows, (bet) => bet.matchKey).map(([key, bets]) => (
              <section className="bet-match" key={key}><MatchHead match={bets[0]!} hasPage={!bets[0]!.cornerLeague} />{bets.map((bet) => <div className="bet-group" key={bet.id}><GoalRow bet={bet} /></div>)}</section>
            ))}</div>
          </section>
        ))}
      <p className="bets-explain">{text.test}</p>
    </>
  );
}

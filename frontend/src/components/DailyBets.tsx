import { ExternalLink } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useDaily } from '../data/queries';
import { isNew, useNewSince } from '../data/last-visit';
import { bookNames, count, dayName, goalOutcome, goalPick, groupBy, matchName, odds, percent, statNames, units, when, type DailyBet, type DailyResponse } from '../domain/count-bets';
import type { StakeChoice } from '../domain/stake-rules';
import { matchDetailPath } from '../domain/match-route';
import { NewLabel } from './BetRow';
import { BetTiles } from './BetTiles';
import { BookMark } from './BookColumns';
import { ComparedBets } from './ComparedBets';
import { LastOddsNote } from './LastOddsNote';
import { modelNames } from './model-names';
import { ResultCurve } from './ResultCurve';
import { StakeCell } from './StakeNote';
import { StateNotice } from './StateNotice';

const counts = { goals: 'Mål', cornerKicks: 'Hörnor', totalShots: 'Skott', shotsOnGoal: 'Skott på mål' };
const results = { won: 'Vinst', lost: 'Förlust', returned: 'Pengarna tillbaka' };
/** Rounded up, so that the odds shown are always enough. */
const least = (fair: number) => odds(Math.ceil(fair * 100 - 1e-6) / 100);

/** What the same bookmaker paid in a later reading, and if the bet is still worth taking. */
function LatestOdds({ bet }: { bet: DailyBet }) {
  if (!bet.latest || bet.status !== 'open') return null;
  const now = bet.latest.odds / bet.fairOdds - 1;
  return (
    <p className="start-pick__now">
      {bet.latest.odds === bet.odds ? `Oddset var detsamma ${when(bet.latest.at)}.` : `Oddset var ${odds(bet.latest.odds)} ${when(bet.latest.at)}${now > 0 ? `, vår EV är då ${percent(now)}` : '. Då är spelet inte plus längre'}.`}
    </p>
  );
}

/** One bet to play: where, at what odds and how low they can go. The leagues followed for corners only have no match page. */
export function DailyCard({ bet, fresh = false }: { bet: DailyBet; fresh?: boolean }) {
  const [name, , search] = modelNames[bet.model];
  return (
    <article className="start-pick" aria-label={`${goalPick(bet)}, ${matchName(bet)}`}>
      <p className="start-pick__match"><span>{bet.cornerLeague ? matchName(bet) : <Link to={matchDetailPath(bet.matchKey)}>{matchName(bet)}</Link>}<span>{bet.leagueName}</span></span><time dateTime={bet.startTime}>{when(bet.startTime)}</time></p>
      <div className="start-pick__head">
        <p><strong>{goalPick(bet)}</strong><span><Link to={`/spel?${search}`}>{name}</Link></span></p>
        <span className="daily-odds"><BookMark book={bet.book} /><span className="bet-row__odds">{odds(bet.odds)}</span></span>
      </div>
      <dl>
        <div><dt>Vi räknar med</dt><dd>{count(bet.expected)}</dd></div>
        <div><dt>Lägsta odds</dt><dd>{least(bet.fairOdds)}</dd></div>
        {bet.score ? <div><dt>{bet.half ? 'Hörnor i halvleken' : counts[bet.stat]}</dt><dd>{goalOutcome(bet.score)}</dd></div> : <div><dt>Vår EV</dt><dd className="is-won">{percent(bet.ev)}</dd></div>}
        <StakeCell stake={bet.stake} />
      </dl>
      <LatestOdds bet={bet} />
      <LastOddsNote bet={bet} />
      {bet.worth !== null && <p className="start-pick__now">Enligt {bet.book === 'bet365' ? 'bet365:s' : 'Unibets'} sista odds, utan avgiften, var spelet värt {percent(bet.worth)}.</p>}
      {(fresh || bet.status !== 'open' || bet.eventUrl) && (
        <p className="start-pick__foot">
          {fresh && <NewLabel />}
          {bet.status === 'waiting' ? <span className="bet-badge">Väntar på rättning</span> : bet.status !== 'open' ? <span className={`bet-badge bet-badge--${bet.status}`}>{results[bet.status]}{bet.status !== 'returned' && ` ${units(bet.profit)}`}</span>
            : bet.eventUrl && <a href={bet.eventUrl} target="_blank" rel="noreferrer">Öppna hos Unibet <ExternalLink size={14} aria-hidden="true" /></a>}
        </p>
      )}
    </article>
  );
}

/** What the result of the whole list says so far. It is read at the looks and never in between. */
export function dailyVerdict({ verdict: { status, bets, next }, looks, summary }: Pick<DailyResponse, 'verdict' | 'looks' | 'summary'>): string {
  const more = next === null ? '' : ` Nästa avläsning kommer efter ${next}.`;
  if (status === 'early') return `Listan läses av efter ${looks.join(' och ')} rättade spel. Hittills är ${summary.settled} rättade, och det är för få för att lita på siffrorna.`;
  const words = { promising: 'var listan lovande: spelen var värda mer än de kostade', even: 'gick det inte att säga om listan är bra eller dålig', drop: 'höll listan inte: spelen var värda mindre än de kostade' };
  return `Efter ${bets} rättade spel ${words[status]}.${more}`;
}

/** The bets of today, or of the next day that has any. They come in the order the matches start. */
export function nextDay(bets: DailyBet[]): [string, DailyBet[]] | undefined {
  return groupBy(bets.filter((bet) => bet.status === 'open'), (bet) => dayName(bet.startTime))[0];
}

/** The whole list and its one result. */
export function DailyBets({ settled, stakes }: { settled: boolean; stakes: StakeChoice | null }) {
  const query = useDaily(settled ? 'settled' : 'pending', stakes);
  const data = query.data;
  const since = useNewSince(settled ? undefined : data?.generatedAt);
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar spelen" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." />;
  const list = !data.bets.length ? (
    <>
      <StateNotice state="empty" title={settled ? 'Listan är ny och har inga rättade spel än' : 'Inga spel just nu'} detail={settled ? 'Den började 1 januari 2027. Spelen rättas några timmar efter matchen.' : 'Listan fylls på när nya odds har hämtats, ungefär varannan timme.'} />
      {settled && <p className="bets-trained">De äldre spelen finns kvar: <Link to="/spel?visa=rattade">rättade spel av modell 218</Link> och <Link to="/spel?visa=topplista">resultat för alla modeller</Link>.</p>}
    </>
  )
    : groupBy(data.bets, (bet) => dayName(bet.startTime)).map(([day, rows]) => (
      <section className="bet-day" key={day}>
        <h2>{day}</h2>
        <div className="daily-grid">{rows.map((bet) => <DailyCard bet={bet} fresh={isNew(bet.placedAt, since)} key={bet.id} />)}</div>
      </section>
    ));
  return (
    <>
      <p className="bets-trained">De bästa spelen från alla matcher, bet365 först. Högst ett spel på skott, ett på skott på mål och ett på hörnor i varje match, och 1 enhet på varje.</p>
      {!settled && list}
      <section className="bet-day">
        <h2>Resultatet för hela listan</h2>
        <BetTiles data={data} stage={null} />
        <p className="bets-trained">{dailyVerdict(data)}{data.worth.average !== null && ` Enligt bolagens sista odds, utan avgiften, var ${data.worth.bets} av spelen värda ${percent(data.worth.average)} i snitt.`}</p>
        {data.curve.length >= 5 && <ResultCurve points={data.curve} />}
        {data.summary.bets > 0 && <ComparedBets label="Resultat för varje del av listan" first="Del" rows={[...(['totalShots', 'shotsOnGoal', 'cornerKicks'] as const).map((name): [string, DailyResponse['summary']] => [statNames[name], data.stats[name]]), ...(['bet365', 'unibet'] as const).map((name): [string, DailyResponse['summary']] => [`Hos ${bookNames[name]}`, data.books[name]]), ...(data.leagues?.corners.bets ? [['I de 11 hörnligorna', data.leagues.corners] as [string, DailyResponse['summary']]] : [])]} />}
      </section>
      {settled && list}
      <p className="bets-explain">Listan väljer bland fyra modeller: Skott med lagform, Skott på mål med lagform, Hörnor med lagform och Hörnor per halvlek. I 11 ligor som vi bara följer för hörnor, till exempel League One, League Two och Primeira Liga, är det bara Hörnor med lagform, alltså hörnor i hela matchen och per lag. Av alla linor som är värda minst 2 % mer än de kostar tar den linan med odds närmast 2. Unibet fyller bara i där bet365 inte har något spel. Ett spel läggs tidigast tre dygn och senast en timme före avspark, och ändras aldrig efteråt. ”Lägsta odds” är där spelet går jämnt ut enligt modellen.</p>
      <p className="bets-explain">Listan gör inte modellerna bättre, den samlar dem. Samma regel på 707 gamla matcher gav 863 spel och +6,3 %, med en felmarginal på 4,2 procentenheter åt varje håll. Det är samma matcher som modellerna testades på, så det är inget nytt bevis, och skott på mål var inte med. I de 11 hörnligorna gav samma regel 1&nbsp;130 spel och +5,3 %, med en felmarginal på 3,5 procentenheter. Att spelen ger vinst är inte bevisat.</p>
    </>
  );
}

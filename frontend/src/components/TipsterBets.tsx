import { useTipster } from '../data/queries';
import { before, bookNames, count, dayName, groupBy, odds, outcome, percent, pick, statNames, units, when, type TipsterBet, type TipsterResponse, type TipsterTest, type TipsterTestName } from '../domain/count-bets';
import type { StakeChoice } from '../domain/stake-rules';
import { BetTiles } from './BetTiles';
import { MatchHead } from './MatchHead';
import { ResultCurve } from './ResultCurve';
import { StakeCell } from './StakeNote';
import { StateNotice } from './StateNotice';

const target = (bet: TipsterBet) => (bet.scope === 'all' ? 'Hela matchen' : bet.scope === 'home' ? bet.homeTeamName : bet.awayTeamName);
const plain = (value: number) => percent(value).replace('+', '');

/** What the test has said. It is read at its number of bets and, if that was open, once more at twice the number. */
function said({ verdict: { status, bets, next } }: TipsterTest): string {
  if (status === 'early') return `Kommer efter ${next} rättade spel`;
  if (status === 'open') return next ? `Oklart efter ${bets} spel, läses en gång till efter ${next}` : `Oklart efter ${bets} spel`;
  return `${status === 'yes' ? 'Ja' : 'Nej'}, efter ${bets} spel`;
}

function TestTable({ data }: { data: TipsterResponse }) {
  return (
    <div className="bet-table bet-table--stack">
      <table aria-label="Resultat för varje prov">
        <thead><tr><th scope="col">Prov</th><th scope="col">Spel</th><th scope="col">Rättade</th><th scope="col">Vunna</th><th scope="col">Resultat</th><th scope="col">Svar</th></tr></thead>
        <tbody>
          {data.tests.map((row) => (
            <tr key={row.test}>
              <th scope="row">{`${row.test}. ${statNames[row.stat]} hos ${bookNames[row.book]}, minst ${plain(row.value - 1)} värde${row.book === 'unibet' ? ', bara över' : ''}`}</th>
              <td data-label="Spel">{row.summary.bets}</td><td data-label="Rättade">{row.summary.settled}</td><td data-label="Vunna">{row.summary.settled ? row.summary.won : '—'}</td>
              <td data-label="Resultat" className={row.summary.roi === null ? undefined : row.summary.roi >= 0 ? 'is-won' : 'is-lost'}>{row.summary.roi === null ? '—' : `${units(row.summary.profit)} (${percent(row.summary.roi)})`}</td>
              <td data-label="Svar" className="test-answer">{said(row)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TipsterRow({ bet }: { bet: TipsterBet }) {
  return (
    <article className="bet-row" aria-label={`${pick(bet)}, ${target(bet)}`}>
      <div className="bet-row__head">
        <p><strong>{pick(bet)}</strong><span>{target(bet)} · {before(bet.minutesBefore)} · prov {bet.tests.join(' och ')}</span></p>
        <span className="bet-row__odds">{odds(bet.odds)}</span>
        {bet.profit === null ? <span className="bet-badge">{bet.status === 'waiting' ? 'Väntar på rättning' : `Pappersspel hos ${bookNames[bet.book]}`}</span>
          : <span className={`bet-badge bet-badge--${bet.status}`}>{bet.status === 'won' ? 'Vinst' : 'Förlust'} {units(bet.profit)}</span>}
      </div>
      <dl className={bet.profit === null ? undefined : 'is-graded'}>
        <div className="is-ours"><dt>Kopian räknar med</dt><dd>{count(bet.expected)}</dd></div>
        <div className="is-market"><dt>{bookNames[bet.book]} räknar med</dt><dd>{count(bet.marketExpected)}</dd></div>
        <div><dt>Vår EV</dt><dd>{percent(bet.ev)}</dd></div>
        <StakeCell stake={bet.stake} />
        {bet.profit !== null && <div><dt>Det blev</dt><dd>{outcome(bet)}</dd></div>}
      </dl>
      {bet.placedLate && <p className="bet-row__note">Tillagt i efterhand, på oddsen vi hade sparat då.</p>}
    </article>
  );
}

/** Bets by a copy of how a tipster counts shots, split into the four tests it is judged by. */
export function TipsterBets({ test, settled, stakes }: { test: TipsterTestName | null; settled: boolean; stakes: StakeChoice | null }) {
  const query = useTipster({ test, status: settled ? 'settled' : 'pending', limit: 200, stakes });
  const data = query.data;
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar spelen" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." />;
  return (
    <>
      <section className="bet-day">
        <h2>Tipsterkopian</h2>
        <p className="bets-trained">Vi har räknat ut ungefär hur en tipster väljer sina spel på skott och skott på mål. Kopian tar ligans snitt och väger in hur mycket laget skjuter och hur mycket motståndaren släpper till. Den spelar 1 enhet på papper när oddset är tydligt högre än det borde vara. Den tar inte exakt samma spel som tipstern.</p>
        <BetTiles data={data} stage={null} />
        <p className="bets-trained">Det är inte bevisat att spelen ger vinst. Fyra prov ska visa det, och reglerna låstes innan den första matchen hade börjat. Varje prov läses av en gång, och en gång till om svaret var oklart.</p>
        <TestTable data={data} />
        {!data.staking && data.all.settled > 0 && <p className="bets-trained">{`Att jämföra med: om kopian hade spelat alla ${data.all.settled} linor den räknat på hos bet365 vore resultatet ${units(data.all.profit)} (${percent(data.all.roi)}).`}</p>}
        {data.curve.length >= 5 && <ResultCurve points={data.curve} />}
      </section>
      {!data.bets.length ? <StateNotice state="empty" title={settled ? 'Inga rättade spel än' : 'Inga kommande spel just nu'} detail={settled ? 'Spelen rättas några timmar efter matchen.' : 'Spelen kommer dygnet före match i Premier League, Championship, La Liga, Serie A, Bundesliga och Ligue 1.'} />
        : groupBy(data.bets, (bet) => dayName(bet.startTime)).map(([day, rows]) => (
          <section className="bet-day" key={day}>
            <h2>{day}</h2>
            <div className="bet-grid">{groupBy(rows, (bet) => bet.matchKey).map(([key, bets]) => (
              <section className="bet-match" key={key}><MatchHead match={bets[0]!} />{bets.map((bet) => <div className="bet-group" key={bet.id}><TipsterRow bet={bet} /></div>)}</section>
            ))}</div>
          </section>
        ))}
      <p className="bets-explain">{`Matcher från ${when(data.begin)} räknas. Varje lina prövas en gång, på det första oddset vi sparat inom ett dygn före avspark. Alla spel i prov A är också med i prov B. Ja betyder att vinsten är så stor att den knappast är tur, och nej att spelen har gått back. På gamla matcher gick kopian bra mot det första oddset, men de matcherna användes när vi byggde den, så det bevisar ingenting.`}</p>
    </>
  );
}

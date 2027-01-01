import { useDisagreement } from '../data/queries';
import {
  before, bookNames, dayName, groupBy, odds, outcome, percent, pick, units, type CountStat, type DisagreementBet, type DisagreementGroup, type DisagreementResponse, type Judge,
} from '../domain/count-bets';
import type { StakeChoice } from '../domain/stake-rules';
import { BetTiles } from './BetTiles';
import { LastOddsNote } from './LastOddsNote';
import { MatchHead } from './MatchHead';
import { ResultCurve } from './ResultCurve';
import { StakeCell } from './StakeNote';
import { StateNotice } from './StateNotice';

const judgeNames = { ...bookNames, pinnacle: 'Pinnacle' };
const target = (bet: DisagreementBet) => (bet.scope === 'all' ? 'Hela matchen' : bet.scope === 'home' ? bet.homeTeamName : bet.awayTeamName);

/** Who else thinks the bet is good. Nothing is shown when they have no opinion. */
function Votes({ bet }: { bet: DisagreementBet }) {
  const votes = ([['Modell 218', bet.agrees218], ['Pinnacle', bet.agreesPinnacle]] as const).filter(([, agrees]) => agrees !== null);
  if (!votes.length) return null;
  return <p className="bet-row__note apart-votes">{votes.map(([name, agrees]) => <span className={`bet-strength is-${agrees ? 'safe' : 'weak'}`} key={name}>{name} {agrees ? 'håller med' : 'håller inte med'}</span>)}</p>;
}

function ApartRow({ bet }: { bet: DisagreementBet }) {
  return (
    <article className="bet-row" aria-label={`${pick(bet)}, ${target(bet)}`}>
      <div className="bet-row__head">
        <p><strong>{pick(bet)}</strong><span>{target(bet)} · {before(bet.minutesBefore)}</span></p>
        <span className="bet-row__odds">{odds(bet.odds)}</span>
        {bet.profit === null ? <span className="bet-badge">{bet.status === 'waiting' ? 'Väntar på rättning' : `Pappersspel hos ${bookNames[bet.book]}`}</span>
          : <span className={`bet-badge bet-badge--${bet.status}`}>{bet.status === 'won' ? 'Vinst' : 'Förlust'} {units(bet.profit)}</span>}
      </div>
      <dl className={bet.profit === null ? undefined : 'is-graded'}>
        <div className="is-ours"><dt>{bookNames[bet.book]} betalar</dt><dd>{odds(bet.odds)}</dd></div>
        <div className="is-market"><dt>Rätt odds enligt {judgeNames[bet.against]}</dt><dd>{odds(bet.fairOdds)}</dd></div>
        <div><dt>Betalar för mycket</dt><dd>{percent(bet.ev)}</dd></div>
        <StakeCell stake={bet.stake} />
        {bet.profit !== null && <div><dt>Det blev</dt><dd>{outcome(bet)}</dd></div>}
      </dl>
      <Votes bet={bet} />
      <LastOddsNote bet={bet} />
    </article>
  );
}

const groupNames: [DisagreementGroup, string][] = [
  ['unibet', 'Spel hos Unibet'], ['bet365', 'Spel hos bet365'], ['with218', 'Modell 218 håller med'], ['without218', 'Modell 218 håller inte med'],
  ['withPinnacle', 'Pinnacle håller med'], ['withoutPinnacle', 'Pinnacle håller inte med'],
  ['oldLeagues', 'Våra vanliga ligor'], ['cornerLeagues', 'Nya ligor, bara hörnor'],
];

/** The same bets split by where they were made and who agreed. */
function Groups({ groups, judge }: { groups: DisagreementResponse['groups']; judge: Judge }) {
  return (
    <div className="bet-table bet-table--stack">
      <table aria-label="Resultat per grupp">
        <thead><tr><th scope="col">Grupp</th><th scope="col">Spel</th><th scope="col">Rättade</th><th scope="col">Vunna</th><th scope="col">Slog sista oddset</th><th scope="col">Resultat</th></tr></thead>
        <tbody>
          {groupNames.filter(([key]) => judge === 'each' || !key.endsWith('Pinnacle')).map(([key, name]) => {
            const row = groups[key];
            return (
              <tr key={key}>
                <th scope="row">{name}</th><td data-label="Spel">{row.bets}</td><td data-label="Rättade">{row.settled}</td><td data-label="Vunna">{row.settled ? row.won : '—'}</td>
                <td data-label="Slog sista oddset">{row.closed ? `${row.beatClose} av ${row.closed}` : '—'}</td>
                <td data-label="Resultat" className={row.roi === null ? undefined : row.roi >= 0 ? 'is-won' : 'is-lost'}>{percent(row.roi)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

const texts: Record<Judge, { title: string; about: string; note: string; empty: string }> = {
  each: {
    title: 'Unibet mot bet365', empty: 'Ett spel dyker upp när bolagen är tillräckligt oense om samma lina.',
    about: 'En egen modell som bara jämför bolagen. Den spelar 1 enhet på papper när Unibet eller bet365 betalar minst 2 % mer än spelet är värt enligt det andra bolaget, dagen före matchen.',
    note: 'Bolagens marginal är borträknad från det andra bolagets odds. Unibet säljer inte under på skott, så där går det bara att spela hos Unibet. Hörnor går åt båda håll. Vi vet inte vilket bolag som har fel, och det är det modellen ska visa.',
  },
  pinnacle: {
    title: 'Pinnacle som domare', empty: 'Ett spel dyker upp när Unibet eller bet365 betalar tillräckligt mycket mer än Pinnacle på samma lina.',
    about: 'En egen modell för hörnor. Den spelar 1 enhet på papper när Unibet eller bet365 betalar minst 2 % mer än spelet är värt enligt Pinnacle, tidigast 36 timmar före matchen.',
    note: 'Pinnacles marginal är borträknad från deras odds. En match kan få ett spel hos varje bolag. Pinnacle har inga odds på skott, så här finns bara hörnor. Det är inte bevisat att Pinnacle har rätt om hörnor, och det är det modellen ska visa.',
  },
};

/** Two models of their own, never mixed: they only compare bookmakers and know nothing about the teams. */
export function DisagreementBets({ stat, settled, stakes, judge }: { stat: CountStat | null; settled: boolean; stakes: StakeChoice | null; judge: Judge }) {
  const query = useDisagreement(judge, { stat, status: settled ? 'settled' : 'pending', limit: 200, stakes });
  const data = query.data;
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar spelen" detail="Det tar bara ett ögonblick." />;
  if (query.isError || !data) return <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." />;
  const text = texts[judge];
  const days = groupBy(data.bets, (bet) => dayName(bet.startTime));
  return (
    <>
      <section className="bet-day">
        <h2>{text.title}</h2>
        <p className="bets-trained">{text.about}</p>
        <BetTiles data={data} stage={null} />
        <p className="bets-trained">{`${data.judged} ${data.judged === 1 ? 'match' : 'matcher'} jämförda, ${data.summary.settled} av ${data.needed} spel rättade. ${data.summary.settled < data.needed ? 'Modellen är inte bevisad, och det är för få spel för att lita på siffrorna.' : ''}`}</p>
        {data.curve.length >= 5 && <ResultCurve points={data.curve} />}
        {data.summary.bets > 0 && <Groups groups={data.groups} judge={judge} />}
      </section>
      {!data.bets.length ? <StateNotice state="empty" title={settled ? 'Inga rättade spel än' : 'Inga kommande spel just nu'} detail={settled ? 'Spelen rättas några timmar efter matchen.' : text.empty} />
        : days.map(([day, rows]) => (
          <section className="bet-day" key={day}>
            <h2>{day}</h2>
            <div className="bet-grid">{groupBy(rows, (bet) => bet.matchKey).map(([key, bets]) => (
              <section className="bet-match" key={key}><MatchHead match={bets[0]!} hasPage={!bets[0]!.cornerLeague} />{bets.map((bet) => <div className="bet-group" key={bet.id}><ApartRow bet={bet} /></div>)}</section>
            ))}</div>
          </section>
        ))}
      <p className="bets-explain">{text.note}</p>
    </>
  );
}

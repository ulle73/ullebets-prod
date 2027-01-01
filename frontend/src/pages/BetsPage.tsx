import { PageTitle } from '../components/PageTitle';
import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { AgreementBets } from '../components/AgreementBets';
import { BestPriceBets } from '../components/BestPriceBets';
import { BetGroup, BetOdds, StrengthLabel } from '../components/BetRow';
import { BetTiles } from '../components/BetTiles';
import { BookColumns, BookMark } from '../components/BookColumns';
import { BookComparison } from '../components/BookComparison';
import { FilterMenu, ViewPicker, type BetFilter } from '../components/BetToolbar';
import { searchFor, viewOf, type BetView } from '../components/bet-views';
import { Choice } from '../components/Choice';
import { ClosingCurve } from '../components/ClosingCurve';
import { ClosingCards, ClosingTable } from '../components/ClosingRecord';
import { ConditionsBets } from '../components/ConditionsBets';
import { DailyBets } from '../components/DailyBets';
import { DisagreementBets } from '../components/DisagreementBets';
import { GoalBets } from '../components/GoalBets';
import { Leaderboard } from '../components/Leaderboard';
import { LineupBets } from '../components/LineupBets';
import { LockBets } from '../components/LockBets';
import { MatchHead } from '../components/MatchHead';
import { PlusLines } from '../components/PlusLines';
import { ResultCurve } from '../components/ResultCurve';
import { StandingBets } from '../components/StandingBets';
import { StakeRuleNote } from '../components/StakeNote';
import { StateNotice } from '../components/StateNotice';
import { StyleBets } from '../components/StyleBets';
import { TipsterBets } from '../components/TipsterBets';
import { useNewSince } from '../data/last-visit';
import { useBet365Bets, useCountBets } from '../data/queries';
import {
  before, betTitle, bookNames, bookOf, books, byBook, closeSide, count, dayName, graded, groupBy, leaderStats, matchName, odds, percent, spanNames, spans, stageNames, stages, statNames, tipsterTests, units, upcoming, when,
  type Bet365Response, type Bookmaker, type CountBet, type CountBetsResponse, type CountModel, type CountStage, type CountStat, type LeaderStat, type OddsSpan,
} from '../domain/count-bets';
import { matchDetailPath } from '../domain/match-route';
import { isStakeChoice, stakeOptions } from '../domain/stake-rules';

const PAGE = 50;
/** How many graded bets of both bookmakers are listed before more are asked for. */
const SHORT = 15;

function MatchCard({ bets, since = null }: { bets: CountBet[]; since?: number | null }) {
  return (
    <section className="bet-match">
      <MatchHead match={bets[0]!} />
      <BetGroup bets={bets} since={since} />
    </section>
  );
}

type BookBets = Record<Bookmaker, CountBet[]>;
/** Why a bookmaker's column is empty when that is not because there was no bet. */
type Silent = Partial<Record<Bookmaker, string>>;

/** Both bookmakers' bets on the same match beside each other. */
function BothCard({ bets, since = null, silent }: { bets: BookBets; since?: number | null; silent: Silent }) {
  return (
    <section className="bet-match">
      <MatchHead match={(bets.unibet[0] ?? bets.bet365[0])!} />
      <BookColumns bets={bets} since={since} silent={silent} />
    </section>
  );
}

/** Matches still to come first, by day. Those that have started can no longer be bet on and come last. */
function MatchDays({ bets, since, both, silent }: { bets: CountBet[]; since: number | null; both: boolean; silent: Silent }) {
  const started = bets.filter((bet) => bet.status === 'waiting');
  const days = groupBy(bets.filter((bet) => bet.status !== 'waiting'), (bet) => dayName(bet.startTime));
  const cards = (rows: CountBet[], started: boolean) => (
    <div className={both ? 'bet-stack' : 'bet-grid'}>
      {groupBy(rows, (bet) => bet.matchKey).map(([key, group]) => (both
        ? <BothCard bets={byBook(group)} since={started ? null : since} silent={silent} key={key} />
        : <MatchCard bets={group} since={started ? null : since} key={key} />))}
    </div>
  );
  return (
    <>
      {days.map(([day, rows]) => <section className="bet-day" key={day}><h2>{day}</h2>{cards(rows, false)}</section>)}
      {started.length > 0 && <section className="bet-day"><h2>Har börjat</h2>{cards(started, true)}</section>}
    </>
  );
}

/** The last odds, coloured by which way they went after our bet. */
function LastOdds({ bet }: { bet: CountBet }) {
  const last = bet.closingMoved?.odds ?? bet.closingOdds;
  if (!last) return <>—</>;
  const gain = bet.odds / last - 1;
  return <span className={`close-${closeSide(gain)}`}>{odds(last)} <small>{percent(gain)}{bet.closingMoved && ' omräknat'}</small></span>;
}

function BetTable({ bets, both = false }: { bets: CountBet[]; /** Bets of both bookmakers, so each row says whose it is. */ both?: boolean }) {
  const early = bets.some((bet) => bet.stage !== 'last');
  return (
    <>
    {early && <p className="bets-trained">Sista oddset: <span className="close-better">grönt</span> = vi fick bättre odds, <span className="close-worse">rött</span> = vi fick sämre, <span className="close-near">gult</span> = typ samma (högst 3 % skillnad), <span className="close-same">vitt</span> = exakt lika.{bets.some((bet) => bet.closingMoved) && ' Omräknade odds räknas inte med i summan.'}</p>}
    <div className={`bet-table bet-table--stack${both ? ' bet-table--both' : ''}`}>
      <table>
        <thead><tr><th>Spel</th>{both && <th>Bolag</th>}<th>När</th><th>Odds</th>{early && <th>Sista oddset</th>}<th>Vi trodde</th><th>Det blev</th><th>Vår EV</th><th>Resultat</th></tr></thead>
        <tbody>
          {bets.map((bet) => (
            <tr key={bet.id}>
              <th scope="row"><Link to={matchDetailPath(bet.matchKey)}>{betTitle(bet)}</Link><span>{matchName(bet)} · {when(bet.startTime)}</span></th>
              {both && <td data-label="Bolag"><BookMark book={bookOf(bet)} /></td>}
              <td data-label="När">{before(bet.minutesBefore)}</td>
              <td data-label="Odds"><BetOdds bet={bet} /></td>
              {early && <td data-label="Sista oddset"><LastOdds bet={bet} /></td>}
              <td data-label="Vi trodde">{count(bet.expected)}</td><td data-label="Det blev">{bet.actual}</td><td data-label="Vår EV"><span>{percent(bet.ev)} <StrengthLabel bet={bet} /></span></td>
              <td data-label="Resultat" className={bet.status === 'won' ? 'is-won' : 'is-lost'}>{units(bet.profit)}{bet.stake !== undefined && <span>{`Insats ${odds(bet.stake)} u`}</span>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
    </>
  );
}

type BookAnswer = CountBetsResponse | Bet365Response;

/** One bookmaker's result in figures. */
function BookFigures({ data, stage, once = false }: { data: BookAnswer; stage: CountStage | null; once?: boolean }) {
  return (
    <>
      <BetTiles data={data} stage={stage} />
      {'sides' in data ? data.summary.settled > 0 && <p className="bets-trained">{(['over', 'under'] as const).map((side) => `${side === 'over' ? 'Över' : 'Under'}: ${data.sides[side].won} av ${data.sides[side].settled} vunna, ${units(data.sides[side].profit)}`).join(' · ')}</p>
        : !stage && data.bets.length > 0 && <p className="bets-trained">{once ? 'Varje match och typ av spel räknas en gång, med det första spelet vi lade.' : 'Här räknas samma match flera gånger, en gång per tid vi spelade. Välj en tid för att jämföra.'}</p>}
    </>
  );
}

/** One bookmaker's graded bets: the last matches and every bet. */
function SettledBets({ data }: { data: BookAnswer }) {
  // The four newest matches in full, everything in the table.
  const latest = groupBy(data.bets, (bet) => bet.matchKey).slice(0, 4);
  const curve = data.curve ?? [];
  if (!data.bets.length) return <StateNotice state="empty" title="Inga rättade spel än" detail="Spelen rättas några timmar efter matchen." />;
  return (
    <>
      {curve.length >= 5 && <ResultCurve points={curve} />}
      <section className="bet-day">
        <h2>Senast rättade</h2>
        <div className="bet-grid">{latest.map(([key, group]) => <MatchCard bets={group} key={key} />)}</div>
      </section>
      <h2>Alla rättade spel</h2>
      <BetTable bets={data.bets} />
    </>
  );
}

/** Both results beside each other, and below them every graded bet in one list, the newest first. */
function SettledBooks({ answers, stage, once, silent, onMore }: { answers: Record<Bookmaker, BookAnswer | undefined>; stage: CountStage | null; once: boolean; silent: Silent; /** Fetches more, when there are more than we have. */ onMore: (() => void) | null }) {
  const [all, setAll] = useState(false);
  const bets = graded(books.flatMap((name) => answers[name] ?? []));
  const curves = books.some((name) => (answers[name]?.curve ?? []).length >= 5);
  return (
    <>
      <div className="book-columns book-columns--results">
        {books.map((name) => (
          <section className={`book-column book-column--${name}`} aria-label={`Resultat hos ${bookNames[name]}`} key={name}>
            <header><BookMark book={name} />{silent[name] && <span>{silent[name]}</span>}</header>
            {answers[name] && <BookFigures data={answers[name]} stage={name === 'unibet' ? stage : null} once={once} />}
            {(answers[name]?.curve ?? []).length >= 5 && <ResultCurve points={answers[name]!.curve!} noted={false} />}
          </section>
        ))}
      </div>
      {curves && <p className="bets-trained">”Mot sista oddset” är hur mycket mer våra odds gav än de sista, ihopräknat. Bolagets avgift är inte borträknad, så linjen är inte vår vinst.</p>}
      <h2>Alla rättade spel</h2>
      {bets.length ? <BetTable bets={all ? bets : bets.slice(0, SHORT)} both /> : <StateNotice state="empty" title="Inga rättade spel än" detail="Spelen rättas några timmar efter matchen." />}
      {((!all && bets.length > SHORT) || onMore) && <button type="button" className="bet-more" onClick={() => { setAll(true); onMore?.(); }}>{!all && !onMore ? `Visa alla ${bets.length}` : 'Visa fler'}</button>}
    </>
  );
}

/** How many tips wait for the last odds and how many have been compared, also those the list has no room for. */
const closingCount = (data: CountBetsResponse, stat: CountStat | null, settled: boolean) => data.closing.stats
  .filter((row) => !stat || row.stat === stat).reduce((sum, row) => sum + (settled ? row.tips - row.pending : row.pending), 0);

function ClosingView({ data, stat, settled }: { data: CountBetsResponse; stat: CountStat | null; settled: boolean }) {
  const tips = data.closing.tips.filter((tip) => (tip.status === 'open' || tip.status === 'waiting') !== settled);
  const total = closingCount(data, stat, settled);
  return (
    <>
      <section className="bet-day">
        <h2>Hur ofta slår CLV-modellen stängningsoddset?</h2>
        <p className="bets-trained">CLV-modellen gissar vilka odds som sjunker före avspark. Vi jämför första oddset med det sista, 5 till 30 minuter före matchen.</p>
        {data.closing.curve && data.closing.curve.points.length > 1 && <ClosingCurve {...data.closing.curve} />}
        <ClosingCards stats={data.closing.stats} stat={stat} />
        <p className="bets-explain">Att slå stängningsoddset är inte samma sak som vinst. I testet var hörntipsen värda −4,7 % när Unibets marginal räknats bort. För skott klarade modellen inte vårt krav, så den siffran kan vara tur. På de 20 nyaste matcherna i testet, från december 2026, syntes ingen fördel alls. Spelen med positivt väntat värde ligger under Kommande och Rättade.</p>
      </section>
      {tips.length > 0 ? <><h2>{settled ? 'Rättade tips' : 'Kommande tips'}</h2>{total > tips.length && <p className="bets-trained">{`Här visas de ${tips.length} ${settled ? 'senaste' : 'närmaste'} av ${total}.`}</p>}<ClosingTable tips={tips} /></>
        : settled ? <StateNotice state="empty" title="Inga rättade tips än" detail="Ett tips rättas mot det sista oddset när matchen är klar." />
          : <StateNotice state="empty" title="Inga kommande tips just nu" detail="Ett tips sparas när vi hämtar första oddset till en match." />}
    </>
  );
}

const isStage = (value: string | null): value is CountStage => value !== null && value in stageNames;
const isSpan = (value: string | null): value is OddsSpan => value !== null && value in spanNames;
const isStat = (value: string | null): value is CountStat => value !== null && value in statNames;
const isLeaderStat = (value: string | null): value is LeaderStat => value !== null && value in leaderStats;

const isBook = (value: string | null): value is Bookmaker => value !== null && value in bookNames;

export function BetsPage() {
  const [params, setParams] = useSearchParams();
  const [limit, setLimit] = useState(PAGE);
  const shown = viewOf(params);
  const model: CountModel = shown.key === 'count_model_v1' ? 'count_model_v1' : 'average_218';
  const rawStat = params.get('typ');
  const stat = isStat(rawStat) ? rawStat : null;
  const rawStage = params.get('tid');
  const stage = isStage(rawStage) ? rawStage : null;
  const view = params.get('visa');
  const settled = view === 'rattade';
  const closing = view === 'stangning';
  const plus = view === 'plus';
  const compare = view === 'jamfor';
  const apart = view === 'oense';
  const eleven = view === 'elvor';
  const price = view === 'pris';
  const conditions = view === 'vader';
  const locks = view === 'las';
  const agreed = view === 'ense';
  const still = view === 'still';
  const leagues = view === 'ligor';
  const asian = view === 'asiatiska';
  const lines = view === 'hornlinor';
  const adaptive = view === 'sjalvjusterande';
  const fresh = view === 'farska-mal';
  const parts = view === 'flera-hornspel';
  const form = view === 'hornor-lagform';
  const halves = view === 'hornor-halvlek';
  const shots = view === 'skott-lagform';
  const targets = view === 'skott-pa-mal-lagform';
  const goals = view === 'mal' || asian || lines || adaptive || fresh || parts || form || halves || shots || targets;
  const tipster = view === 'tipsterkopian';
  const daily = view === 'dagens';
  const test = tipsterTests.find((name) => name === params.get('prov')) ?? null;
  const board = view === 'topplista';
  // Models with a page of their own, without the choices that belong to 218.
  const own = apart || eleven || price || conditions || locks || agreed || still || leagues || goals || tipster || daily;
  const judge = apart && params.get('domare') === 'pinnacle' ? 'pinnacle' : 'each';
  const done = params.get('klart') === 'ja';
  const plusSettled = plus && done;
  const rawSpan = params.get('odds');
  const span = isSpan(rawSpan) ? rawSpan : null;
  const listed = !closing && !plus && !compare && !own && !board;
  const rawBook = params.get('bolag');
  // Dagens modell, the plus lines and the closing odds are about Unibet only, the others need no answer from bet365.
  const book = model === 'count_model_v1' || closing || plus || eleven || price || conditions || locks || agreed || still || leagues || goals || tipster || daily || board ? 'unibet' : isBook(rawBook) ? rawBook : null;
  // The table of all models has both bookmakers' bets in one answer.
  const boardStat = isLeaderStat(rawStat) ? rawStat : null;
  const boardBook = isBook(rawBook) ? rawBook : null;
  // Only 218 and the models built on it label their bets as safer or weak, and the bets at bet365 are always those of 218.
  const labelled = board || (listed && (book === 'bet365' || model === 'average_218'));
  const safe = labelled && params.get('styrka') === 'sakrare';
  const status = settled ? 'settled' : 'pending';
  // One model stakes by value itself, so there that is the start and one unit a choice.
  const rawStakes = params.get('insats');
  const canStake = board || listed || own;
  const stakes = canStake && isStakeChoice(rawStakes) && rawStakes !== (adaptive ? 'value' : 'flat') ? rawStakes : null;
  // One time has one bet per match and type already, and at bet365 there is only one time.
  const canRepeat = listed && book !== 'bet365' && !stage;
  const once = canRepeat && params.get('spel') !== 'alla';
  const unibet = useCountBets({ stat, stage, model, status, safe: safe ? 1 : null, once: once ? 1 : null, limit, stakes });
  const bet365 = useBet365Bets({ stat, status, safe: safe ? 1 : null, limit, stakes }, book !== 'unibet');
  const change = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setLimit(PAGE);
    setParams(next, { replace: true });
  };
  const answers = { unibet, bet365 };
  const chosen = book ? [book] : books;
  const read = chosen.flatMap((name) => answers[name].data ?? []);
  const silent: Silent = Object.fromEntries(chosen.filter((name) => !answers[name].data).map((name) => [name, answers[name].isError ? 'Kunde inte hämtas' : 'Hämtar…']));
  const since = useNewSince(settled || closing || plus || compare || own || board ? undefined : read[0]?.generatedAt);
  const total = (name: CountStage) => unibet.data?.cells.filter((c) => c.stage === name && (!stat || c.stat === stat)).reduce((sum, c) => sum + c.bets, 0) ?? 0;
  const counted = (key: 'pending' | 'settled') => (!read.length ? '' : ` (${closing ? (unibet.data ? closingCount(unibet.data, stat, key === 'settled') : 0) : read.reduce((sum, answer) => sum + answer.counts[key], 0)})`);
  const bets = settled ? [] : upcoming(read);
  const more = read.some((answer) => answer.hasMore) && limit < 200;
  const show = (view: BetView) => { setLimit(PAGE); setParams(searchFor(view, params), { replace: true }); };
  const corners = !(plus || eleven || price || conditions);
  const filters: BetFilter[] = [
    ...(board || (listed && model === 'average_218') ? [{ key: 'bolag', label: 'Spelbolag', value: (board ? boardBook : book) ?? '', options: [{ value: '', text: 'Båda' }, ...books.map((name) => ({ value: name, text: bookNames[name] }))] }] : []),
    ...(board ? [{ key: 'typ', label: 'Typ av spel', value: boardStat ?? '', options: [{ value: '', text: 'Alla' }, ...Object.entries(leaderStats).map(([value, text]) => ({ value, text }))] }] : []),
    ...(judge !== 'pinnacle' && !board && !leagues && !goals && !tipster && !daily ? [{
      key: 'typ', label: 'Typ av spel', value: stat ?? '',
      options: [{ value: '', text: 'Alla' }, ...(['totalShots', 'shotsOnGoal', 'cornerKicks'] as const).filter((name) => (name === 'totalShots' ? !locks : name !== 'cornerKicks' || corners)).map((name) => ({ value: name, text: statNames[name] }))],
    }] : []),
    ...(tipster ? [{ key: 'prov', label: 'Prov', value: test ?? '', options: [{ value: '', text: 'Alla' }, ...tipsterTests.map((name) => ({ value: name, text: `Prov ${name}` }))] }] : []),
    ...(canStake ? [{ key: 'insats', label: 'Insats på varje spel', value: stakes ?? '', options: stakeOptions(adaptive) }] : []),
    ...(labelled ? [{ key: 'styrka', label: 'Säkrare eller svaga spel', value: safe ? 'sakrare' : '', options: [{ value: '', text: 'Säkrare och svaga' }, { value: 'sakrare', text: 'Bara säkrare' }] }] : []),
    // No prices are fetched 12 hours before kickoff today, so that choice only shows up if there are bets.
    ...((listed && book !== 'bet365') || plus ? [{
      key: 'tid', label: 'När vi spelade', note: listed && !book ? 'Gäller bara Unibet' : undefined, value: stage ?? '',
      options: [{ value: '', text: 'Alla tider' }, ...stages.filter((name) => name !== '12h' || total(name) > 0).map((name) => ({ value: name, text: stageNames[name], ...(plus ? {} : { bets: total(name) }) }))],
    }] : []),
    ...(canRepeat ? [{ key: 'spel', label: 'Samma spel vid flera tider', note: book ? undefined : 'Gäller bara Unibet', value: once ? '' : 'alla', options: [{ value: '', text: 'Räkna en gång' }, { value: 'alla', text: 'Räkna varje gång' }] }] : []),
    ...(plus ? [{ key: 'odds', label: 'Odds', value: span ?? '', options: [{ value: '', text: 'Alla odds' }, ...spans.map((name) => ({ value: name, text: spanNames[name] }))] }] : []),
  ];
  const clear = () => {
    const next = new URLSearchParams(params);
    for (const filter of filters) next.delete(filter.key);
    setLimit(PAGE);
    setParams(next, { replace: true });
  };

  return (
    <div className="page-stack bets-page">
      <header className="bets-header">
        <PageTitle name="Spel" />
        <div><h1>Spel</h1><p>{listed && !stakes ? 'Modellen spelar 1 enhet på papper när den tycker att oddset är för högt.' : 'Allt spelas på papper.'} Inga riktiga pengar.</p></div>
        {!board && <Link to="/spel?visa=topplista">Alla modeller</Link>}
      </header>
      <div className="bet-toolbar">
        <ViewPicker value={shown} onChange={show} />
        {(listed || plus || own || closing) && <Choice label="Kommande eller rättade spel" value={settled || done ? 'ja' : ''} onChange={(v) => (listed ? change('visa', v && 'rattade') : change('klart', v))}
          options={[['', `Kommande${listed || closing ? counted('pending') : ''}`], ['ja', `Rättade${listed || closing ? counted('settled') : ''}`]]} />}
        {filters.length > 0 && <FilterMenu filters={filters} onChange={change} onClear={clear} />}
      </div>
      {book !== 'unibet' && !compare && !apart && <p className="bets-trained">På bet365 spelar modell 218 en gång per match, dagen före, både över och under på skott och skott på mål. Spelen där är nya och än så länge inte bevisat bra.</p>}
      {stakes && <StakeRuleNote rule={stakes} />}
      {board ? <Leaderboard safe={safe} stat={boardStat} book={boardBook} stakes={stakes} /> : daily ? <DailyBets settled={done} stakes={stakes} /> : goals ? <GoalBets kind={asian ? 'asian' : lines ? 'lines' : adaptive ? 'adaptive' : fresh ? 'fresh' : parts ? 'parts' : form ? 'form' : halves ? 'halves' : shots ? 'shots' : targets ? 'targets' : 'goals'} settled={done} stakes={stakes} /> : leagues ? <StyleBets settled={done} stakes={stakes} /> : tipster ? <TipsterBets test={test} settled={done} stakes={stakes} /> : still ? <StandingBets stat={stat} settled={done} stakes={stakes} /> : agreed ? <AgreementBets stat={stat} settled={done} stakes={stakes} /> : locks ? <LockBets stat={stat === 'totalShots' ? null : stat} settled={done} stakes={stakes} /> : conditions ? <ConditionsBets stat={stat === 'cornerKicks' ? null : stat} settled={done} stakes={stakes} /> : price ? <BestPriceBets stat={stat === 'cornerKicks' ? null : stat} settled={done} stakes={stakes} /> : eleven ? <LineupBets stat={stat === 'cornerKicks' ? null : stat} settled={done} stakes={stakes} /> : apart ? <DisagreementBets stat={judge === 'pinnacle' ? null : stat} settled={done} judge={judge} stakes={stakes} /> : compare ? <BookComparison stat={stat} /> : plus ? <PlusLines stat={stat === 'cornerKicks' ? null : stat} stage={stage} span={span} settled={plusSettled} />
        : !read.length ? (chosen.some((name) => answers[name].isLoading) ? <StateNotice state="loading" title="Hämtar spelen" detail="Det tar bara ett ögonblick." />
          : <StateNotice state="failed" title="Spelen kunde inte hämtas" detail="Försök igen om en stund." />)
          : closing ? unibet.data && <ClosingView data={unibet.data} stat={stat} settled={done} /> : (
            <>
              {settled ? (book === null
                ? <SettledBooks answers={{ unibet: unibet.data, bet365: bet365.data }} stage={stage} once={once} silent={silent} onMore={more ? () => setLimit(200) : null} />
                : read[0] && <><BookFigures data={read[0]} stage={book === 'unibet' ? stage : null} once={once} /><SettledBets data={read[0]} /></>
              ) : !bets.length ? (
                <StateNotice state="empty" title={safe ? 'Inga säkrare spel just nu' : 'Inga kommande spel just nu'}
                  detail={safe ? 'Ta bort filtret för att se om det finns andra spel.' : book === 'bet365' ? 'Spelen på bet365 läggs 18 till 36 timmar före avspark.'
                    : model === 'average_218' ? 'Modell 218 spelar sällan. Hos Unibet tar den bara över på skott och skott på mål, till odds mellan 1,50 och 4. Spelen från Dagens modell finns kvar, byt modell här ovanför.'
                      : 'Ett spel dyker upp här när vi har hämtat nya odds och modellen tycker att något är för högt.'} />
              ) : <MatchDays bets={bets} since={since} both={book === null} silent={silent} />}
              {more && !(settled && book === null) && <button type="button" className="bet-more" onClick={() => setLimit(200)}>Visa fler</button>}
            </>
          )}
    </div>
  );
}

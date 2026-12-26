import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { BetGroup } from '../components/BetRow';
import { CheckpointTimeline } from '../components/CheckpointTimeline';
import { SignalCard } from '../components/SignalCard';
import { Skeleton } from '../components/Skeleton';
import { MatchRareEvents } from '../components/RareEvents';
import { StateNotice } from '../components/StateNotice';
import { useCountBets, useMatchDetail } from '../data/queries';
import { betCount } from '../domain/count-bets';
import { formatClv, formatExpectedRoi, formatOdds, formatProbability } from '../domain/formatters';
import { BetBuilder } from './match-detail/BetBuilder';
import { FirstGoalPanel } from './match-detail/FirstGoalPanel';
import { MatchForecasts } from './match-detail/ForecastHistory';
import { expectedCounts } from '../domain/habits';
import { goalsBefore } from '../domain/live-goals';
import { minuteNow } from '../domain/match-clock';
import { LiveShots, type LiveTeam } from './match-detail/LiveShots';
import { MarketOdds } from './match-detail/MarketOdds';
import { MatchHabits } from './match-detail/MatchHabits';
import { MatchLineups } from './match-detail/MatchLineups';
import { ScorersPanel } from './match-detail/ScorersPanel';
import { GoalBetsPanel } from './match-detail/GoalBetsPanel';
import { BookComparison } from './match-detail/BookComparison';
import { MatchBrief } from './match-detail/MatchBrief';
import { MatchHeader, PERIODS } from './match-detail/MatchHeader';
import { MatchShots } from './match-detail/MatchShots';
import { RecentMatches } from './match-detail/RecentMatches';
import { SectionNav, type Section } from './match-detail/SectionNav';
import { shotForecast } from './match-detail/shot-forecast';
import { HalfTimeCorners, ShotTempo } from './match-detail/ShotTempo';
import { StatComparison } from './match-detail/StatComparison';
import { TenMinuteChart } from './match-detail/TenMinuteChart';
import { Choice } from '../components/Choice';
import type { HabitSide } from '../components/habits/HabitTable';
import { MissingShots } from '../components/habits/ShooterTable';
import {
  buildFirstGoalView,
  buildHalfTimeCorners,
  buildShotTempoView,
  buildStatComparison,
  buildTenMinuteView,
  type MatchPeriod,
} from './match-detail/view-model';

type MatchTab = 'statistics' | 'odds' | 'backtest';

const TABS: Array<{ value: MatchTab; label: string }> = [
  { value: 'statistics', label: 'Statistik' },
  { value: 'odds', label: 'Odds' },
  { value: 'backtest', label: 'Backtest' },
];

function abbreviation(name: string | null, fallback: string): string {
  return name?.replace(/[^\p{L}\p{N}]/gu, '').slice(0, 3).toLocaleUpperCase('sv-SE') || fallback;
}

function checkpointLabel(value: string | null | undefined): string {
  return value?.replace('T_MINUS_', 'T-').replace(/M$/, 'm').replace(/H$/, 'H').replace(/D$/, 'D') ?? 'saknas';
}

export function MatchDetailPage() {
  const { matchId } = useParams();
  const detail = useMatchDetail(matchId);
  const matchKey = detail.data?.match.matchKey;
  const bets = useCountBets({ stat: null, match: matchKey ?? '', model: 'all', limit: 100 }, Boolean(matchKey)).data?.bets ?? [];
  const [period, setPeriod] = useState<MatchPeriod>('ALL');
  const [tab, setTab] = useState<MatchTab>('statistics');
  const [now] = useState(() => Date.now());

  if (detail.isLoading) return <Skeleton title="Läser match" />;
  if (detail.isError || !detail.data) return <StateNotice state="failed" title="Matchen kunde inte läsas" detail="Försök igen om en stund." />;

  const data = detail.data;
  const match = data.match;
  const teamProfiles = data.teamProfiles ?? { home: null, away: null };
  const analyticsData = data.teamProfiles ? data : { ...data, teamProfiles };
  const forwardSelections = data.forwardSelections ?? [];
  const forwardResults = data.forwardResults ?? [];
  const corners = buildHalfTimeCorners(analyticsData);
  const statRows = buildStatComparison(analyticsData, period);
  // Panels that would hold nothing but dashes are left out. A league that was just added has no shots or goal times stored.
  const tempo = buildShotTempoView(analyticsData);
  const tenMinutes = buildTenMinuteView(analyticsData);
  const firstGoal = buildFirstGoalView(analyticsData);
  const hasTempo = tempo.some((state) => state.home.value !== null || state.away.value !== null);
  const hasTenMinutes = [tenMinutes.home, tenMinutes.away].some((team) => [...team.forValues, ...team.againstValues].some((value) => value !== null));
  const hasFirstGoal = [firstGoal.home, firstGoal.away].some((team) => team.scoreFirstPercentage !== null || team.concedeFirstPercentage !== null);
  const homeShort = abbreviation(match.homeTeamName, 'HEM');
  const awayShort = abbreviation(match.awayTeamName, 'BOR');
  const sides: HabitSide[] = (['home', 'away'] as const).flatMap((tone) => {
    const habits = teamProfiles[tone]?.specials.habits;
    return habits && Object.keys(habits.traits).length ? [{ tone, habits, name: (tone === 'home' ? match.homeTeamName : match.awayTeamName) ?? (tone === 'home' ? homeShort : awayShort) }] : [];
  });
  const live = match.state === 'finished' ? null : (['home', 'away'] as const).map((tone): LiveTeam | null => {
    const before = shotForecast(data.marketOffers, sides, tone);
    return before === null ? null : { tone, before, name: (tone === 'home' ? match.homeTeamName : match.awayTeamName) ?? (tone === 'home' ? homeShort : awayShort) };
  });

  const rates = (['home', 'away'] as const).map((tone) => teamProfiles[tone]?.specials.habits?.goals);

  const context = data.context?.home.length || data.context?.away.length ? data.context : null;
  const parts: Section[] = [
    ...(data.shots ? [['skotten', 'Skotten']] satisfies Section[] : []),
    ...(context ? [['form', 'Form']] satisfies Section[] : []),
    ...(sides.length ? [['lagen', 'Lagen']] satisfies Section[] : []),
    ...(match.state !== 'finished' && expectedCounts(teamProfiles.home?.specials.habits, teamProfiles.away?.specials.habits).length ? [['vantat', 'Väntat']] satisfies Section[] : []),
    ...(sides.some((side) => side.habits.shooters.length) ? [['skyttar', 'Skyttar']] satisfies Section[] : []),
    ...(sides.some((side) => side.habits.booked?.length) ? [['kort', 'Kort']] satisfies Section[] : []),
    ...(live?.[0] && live[1] ? [['live', 'Live']] satisfies Section[] : []),
    ['lagstatistik', 'Statistik'],
    ...(corners || hasTempo ? [['stallning', 'Ställning']] satisfies Section[] : []),
  ];

  return (
    <article className="match-analytics-page">
      <nav className="match-tabs" role="tablist" aria-label="Matchdetaljer">
        {TABS.map((item) => (
          <button
            type="button"
            role="tab"
            aria-selected={tab === item.value}
            className={tab === item.value ? 'is-active' : ''}
            key={item.value}
            onClick={() => setTab(item.value)}
          >
            {item.label}
          </button>
        ))}
      </nav>

      <MatchHeader
        match={match}
        homeProfile={teamProfiles.home}
        awayProfile={teamProfiles.away}
        places={data.context?.places}
        period={period}
        onPeriodChange={setPeriod}
        showPeriods={tab === 'odds'}
      />

      {tab === 'statistics' ? (
        <div className="analytics-sections" role="tabpanel" aria-label="Statistik">
          <SectionNav sections={parts} />
          {data.shots && <MatchShots key={match.matchKey} data={data.shots} homeName={match.homeTeamName ?? homeShort} awayName={match.awayTeamName ?? awayShort} />}
          {match.state !== 'finished' && <MatchBrief home={teamProfiles.home?.specials.habits ?? undefined} away={teamProfiles.away?.specials.habits ?? undefined} homeName={match.homeTeamName ?? homeShort} awayName={match.awayTeamName ?? awayShort} lineup={data.lineup} result={data.otherBooks?.result} />}
          {bets.length > 0 && (
            <section className="analytics-panel match-bets" aria-label="Våra spel">
              <header className="analytics-section-title analytics-panel--padded"><h2>Våra spel</h2><span>{betCount(bets)}</span></header>
              <BetGroup bets={bets} />
            </section>
          )}
          <MatchLineups lineup={data.lineup} referee={data.referee} homeName={match.homeTeamName ?? homeShort} awayName={match.awayTeamName ?? awayShort} />
          {context && <RecentMatches context={context} homeName={match.homeTeamName ?? homeShort} awayName={match.awayTeamName ?? awayShort} />}
          {sides.length > 0 && <MatchHabits sides={sides} lineup={data.lineup} played={match.state === 'finished'} />}
          {match.state !== 'finished' && <MatchRareEvents leagueKey={match.leagueKey} />}
          {live?.[0] && live[1] && <LiveShots key={match.matchKey} teams={[live[0], live[1]]} goalsBefore={rates[0] && rates[1] ? goalsBefore(rates[0], rates[1]) : null} minuteByClock={minuteNow(match, now)} />}
          <section id="lagstatistik" className="analytics-panel" aria-label="Lagstatistik">
            <header className="analytics-section-title"><h2>Lagstatistik</h2><Choice label="Matchperiod" value={period} onChange={setPeriod} options={PERIODS.map((item) => [item.value, item.label])} /></header>
            {statRows.length ? <><StatComparison rows={statRows} homeName={match.homeTeamName} awayName={match.awayTeamName} />{statRows.every((row) => row.allMatches) ? <p className="habit-note">Räknat på lagens alla matcher och justerat för att {homeShort} spelar hemma och {awayShort} borta. På senare matcher låg det närmare än att bara räkna hemma- eller bortamatcher.</p> : <p className="habit-note">Hemmalagets siffror kommer från hemmamatcher och bortalagets från bortamatcher. Att ett lag har sett extra starkt ut hemma eller borta säger inget säkert om nästa match: <Link to="/statistik?visa=myter&amne=form">för mål och skott försvann skillnaden i vårt test</Link>.</p>}</> : <StateNotice state="empty" title="Statistik saknas för perioden" detail="Välj en annan period." />}
          </section>
          {corners && <HalfTimeCorners states={corners} homeName={match.homeTeamName ?? homeShort} awayName={match.awayTeamName ?? awayShort} homeLabel={homeShort} awayLabel={awayShort} />}
          {hasTempo || hasTenMinutes || hasFirstGoal ? <MissingShots teams={sides} />
            : <p className="missing-shots" role="status"><strong>Allt är inte hämtat än.</strong> Skyttar, skott beroende på ställningen, skott per 10 minuter och första målet saknas för de här lagen.</p>}
          {hasTempo && <ShotTempo id={corners ? undefined : 'stallning'} states={tempo} homeName={match.homeTeamName ?? homeShort} awayName={match.awayTeamName ?? awayShort} homeLabel={homeShort} awayLabel={awayShort} />}
          {hasTenMinutes && <TenMinuteChart view={tenMinutes} homeName={match.homeTeamName ?? homeShort} awayName={match.awayTeamName ?? awayShort} />}
          {hasFirstGoal && <FirstGoalPanel view={firstGoal} homeName={match.homeTeamName ?? homeShort} awayName={match.awayTeamName ?? awayShort} />}
        </div>
      ) : null}

      {tab === 'odds' ? (
        <div className="analytics-sections" role="tabpanel" aria-label="Odds">
          {period === 'ALL' && <BookComparison offers={data.marketOffers} other={data.otherBooks?.lines} homeName={match.homeTeamName ?? homeShort} awayName={match.awayTeamName ?? awayShort} />}
          {period === 'ALL' && <><GoalBetsPanel matchKey={match.matchKey} /><ScorersPanel matchKey={match.matchKey} /></>}
          <MarketOdds matchKey={match.matchKey} offers={data.marketOffers} period={period} homeName={match.homeTeamName ?? homeShort} awayName={match.awayTeamName ?? awayShort} />
          <MatchForecasts key={match.matchKey} matchKey={match.matchKey} period={period} />
          <section className="analytics-panel analytics-panel--padded">
            <header className="analytics-section-title"><h2>Oddshämtningar</h2><span>Svensk tid</span></header>
            {data.checkpoints.length ? <CheckpointTimeline checkpoints={data.checkpoints} /> : <StateNotice state="empty" title="Inga odds hämtade än" detail="De hämtas flera gånger fram till avspark." />}
          </section>
          <section className="analytics-panel analytics-panel--padded">
            <header className="analytics-section-title"><h2>Äldre modellers spel</h2><span>{forwardSelections.length + forwardResults.length} rader</span></header>
            {forwardSelections.length || forwardResults.length ? (
              <div className="analytics-evidence-list">
                {forwardSelections.map((selection, index) => (
                  <article className="analytics-evidence-row" key={selection.selectionKey ?? selection.predictionKey ?? `selection:${index}`}>
                    <div><strong>{selection.direction?.toLocaleUpperCase('sv-SE') ?? '—'} {selection.statKey ?? 'Stat'} · {selection.scope ?? '—'} · {selection.period ?? '—'}</strong><small>Lina {selection.lineValue?.toLocaleString('sv-SE') ?? '—'} · odds {formatOdds(selection.selectedOdds)} · {selection.observationCount ?? 1} obs · bäst {checkpointLabel(selection.bestSnapshotLabel ?? selection.snapshotLabel)}</small></div>
                    <span>Modell P {formatProbability(selection.predictedWinProbability)}</span>
                    <span>EV {formatExpectedRoi(selection.expectedRoiUnits)}</span>
                  </article>
                ))}
                {forwardResults.map((result, index) => (
                  <article className="analytics-evidence-row analytics-evidence-row--settled" key={result.resultLoopKey ?? result.predictionKey ?? `result:${index}`}>
                    <div><strong>{result.settlementResult?.toLocaleUpperCase('sv-SE') ?? result.resultLoopStatus ?? 'RESULTAT'}</strong><small>Utfall {result.actualValue?.toLocaleString('sv-SE') ?? '—'} · PnL {result.pnlUnits === null ? '—' : `${result.pnlUnits > 0 ? '+' : ''}${result.pnlUnits.toLocaleString('sv-SE')} u`} · {result.observationCount ?? 1} obs</small></div>
                    <span>{result.officialClv ? `CLV ${formatClv(result.clvPct)}` : 'CLV saknas'}</span>
                    <span>{result.closingOdds === null ? 'Closing saknas' : `Close ${formatOdds(result.closingOdds)}`}</span>
                  </article>
                ))}
              </div>
            ) : <StateNotice state="empty" title="Inga spel från äldre modeller" detail="De äldre modellerna hittade inget på den här matchen." />}
          </section>
        </div>
      ) : null}

      {tab === 'backtest' ? (
        <div className="analytics-sections" role="tabpanel" aria-label="Backtest">
          <BetBuilder key={match.matchKey} data={data} homeName={match.homeTeamName ?? homeShort} awayName={match.awayTeamName ?? awayShort} />
          <section className="analytics-panel analytics-panel--padded">
            <header className="analytics-section-title"><h2>Historiska matchups</h2></header>
            {data.matchups.length ? <div className="detail-signal-grid">{data.matchups.map((row) => <SignalCard key={row.entryKey} signal={row} />)}</div> : <StateNotice state="empty" title="Ingen matchup-ranking" detail="Det finns inget sparat för den här matchen." />}
          </section>
        </div>
      ) : null}
    </article>
  );
}

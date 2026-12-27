import { ChevronDown, SlidersHorizontal } from 'lucide-react';
import { useSearchParams } from 'react-router-dom';
import { Choice } from '../components/Choice';
import { FormulaPerformanceFilters } from '../components/FormulaPerformanceFilters';
import { FormulaPerformanceTable } from '../components/FormulaPerformanceTable';
import { MetricTile } from '../components/MetricTile';
import { PageHeader } from '../components/PageHeader';
import { PaginationBar } from '../components/PaginationBar';
import { StateNotice } from '../components/StateNotice';
import { formulaPerformanceQueryFromSearch } from '../data/formula-performance-query';
import { useFormulaPerformance, useModel } from '../data/queries';
import { patchSearchParams } from '../data/workflow-query';
import { when } from '../domain/count-bets';
import type { FormulaPerformanceResponse, ModelResponse } from '../domain/types';

const count = (value: number) => value.toLocaleString('sv-SE');
const plural = (value: number, one: string, many: string) => `${count(value)} ${value === 1 ? one : many}`;

function percentage(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—';
  const sign = value > 0 ? '+' : value < 0 ? '−' : '';
  // A tiny change must not look like none at all.
  const digits = value !== 0 && Math.abs(value) < 0.05 ? 4 : 1;
  return `${sign}${Math.abs(value).toLocaleString('sv-SE', { minimumFractionDigits: 1, maximumFractionDigits: digits })} %`;
}

const toneOf = (value: number | null | undefined) => (value === null || value === undefined ? 'neutral' as const : value >= 0 ? 'good' as const : 'bad' as const);

function PolicyReview({ data }: { data: NonNullable<FormulaPerformanceResponse['policyReview']> }) {
  return (
    <section className="old-model" aria-labelledby="policy-review-heading">
      <h2 id="policy-review-heading">{data.passed === 0 ? `Ingen av ${data.evaluated} strategier klarar kraven` : `${data.passed} av ${data.evaluated} strategier klarar kraven`}</h2>
      <p>En strategi är en modell med regler för vilka spel den får ta. Reglerna bestämdes innan matcherna spelades. Här är de två viktigaste.</p>
      <div className="policy-comparison">
        {data.policies.map((row) => (
          <article key={row.id}>
            <h3>{row.label}</h3>
            <strong className={row.roiPct !== null && row.roiPct < 0 ? 'is-negative' : ''}>{percentage(row.roiPct)}</strong>
            <p>{plural(row.settled, 'avgjort spel', 'avgjorda spel')} i {plural(row.matches, 'match', 'matcher')}</p>
            {row.lowPct !== null && row.highPct !== null && <p>Troligen mellan {percentage(row.lowPct)} och {percentage(row.highPct)}</p>}
            <p>{row.official === null ? 'Inte jämfört med sista oddset än' : `Mot sista oddset ${percentage(row.meanClvPct)}, räknat på ${row.official} av ${row.selected} spel`}</p>
          </article>
        ))}
      </div>
      <p className="habit-note">Uppdaterat {when(data.asOf)}. ”Troligen mellan” betyder 95 % säkerhet, och räknar med att flera spel kan gälla samma match.</p>
    </section>
  );
}

type Evaluation = NonNullable<NonNullable<FormulaPerformanceResponse['adaptive']>['evaluation']>;

function EvaluationChecks({ report }: { report: Evaluation }) {
  const { gates, earlier, official, roiLower95, adjustedP } = report;
  if (!gates) return null;
  const closing = earlier && official != null
    ? `${official} av ${earlier} tidiga spel gick att jämföra, ${percentage(report.meanClvPct)} i snitt.`
    : 'Inga tidiga spel att jämföra än.';
  const result = roiLower95 != null && adjustedP != null
    ? `Lägsta troliga resultat är ${percentage(Math.max(-100, 100 * roiLower95))}. Risken att det är slump är ${adjustedP.toLocaleString('sv-SE', { maximumSignificantDigits: 2 })}.`
    : 'För få spel för att räkna än.';
  const checks = [
    [gates.sample, 'Tillräckligt många spel', `${report.selections} av minst 300 spel, i ${report.selectionMatches} av minst 150 matcher.`],
    [gates.brier, 'Träffsäkerhet', 'Ska ha mindre fel än allt den jämförs med.'],
    [gates.closing, 'Slår sista oddset', `${closing} Minst 80 % ska gå att jämföra och snittet ska vara plus.`],
    [gates.roi, 'Går plus', `${result} Resultatet ska vara över noll även i det sämre fallet, och risken under 0,05.`],
    [gates.integrity, 'Rätt data', `${report.invalid} ogiltiga gissningar. Det ska vara noll.`],
  ] as const;
  return (
    <details className="evaluation-checks">
      <summary>Krav innan vi litar på den: {checks.filter(([passed]) => passed).length} av {checks.length} klara</summary>
      <ul>{checks.map(([passed, name, description]) => (
        <li key={name}><strong>{name}</strong><span className={passed ? 'is-passed' : undefined}>{passed ? 'Klart' : 'Inte än'}</span><p>{description}</p></li>
      ))}</ul>
    </details>
  );
}

/** A model that learns from its own results, held against the price it was up against. */
function LearningTest({ data }: { data: NonNullable<FormulaPerformanceResponse['adaptive']> }) {
  const report = data.evaluation;
  const shots = data.v6Weight === null;
  const heading = shots ? 'shot-heading' : 'adaptive-heading';
  const error = (score: number | null | undefined) => score?.toLocaleString('sv-SE', { minimumFractionDigits: 4, maximumFractionDigits: 4 }) ?? '—';
  const untaught = shots ? [['totalShots', 'skott'], ['shotsOnGoal', 'skott på mål']].filter(([key]) => !data.trainedStats?.includes(key!)).map(([, name]) => name) : [];
  return (
    <section className="old-model" aria-labelledby={heading}>
      <h2 id={heading}>{shots ? 'Skott: lagstatistik mot oddset' : 'Hörnor: modellen som lär sig själv'}</h2>
      <p>
        Lärde sig senast {when(data.fittedAt)}, av {plural(data.trainingMatches, 'match', 'matcher')}.
        {data.v6Weight === null ? ' Den väger ihop lagens statistik med oddset.'
          : data.v6Weight === 0 ? ' Just nu litar den helt på oddset, så den hittar inga egna spel.'
            : ` Den litar ${data.v6Weight.toLocaleString('sv-SE', { style: 'percent', maximumFractionDigits: 1 })} på vår modell V6 och resten på oddset.`}
        {untaught.length > 0 && ` Den väntar på matcher att lära sig ${untaught.join(' och ')} av.`}
      </p>
      {report && report.pairedRows > 0 ? (
        <>
          <div className="metric-tile-grid metric-tile-grid--3 old-totals">
            <MetricTile label="Prövad på" value={plural(report.pairedMatches, 'match', 'matcher')} detail={`${count(report.pairedRows)} gissningar · ${count(report.pending)} väntar`} />
            <MetricTile label="Fel i snitt" value={error(report.brier.adaptive)} detail={[`Oddset ${error(report.brier.market)}`, `V6 ${error(report.brier.v6)}`, ...(shots ? [`Utan lagstatistik ${error(report.brier.control)}`] : [])].join(' · ')} />
            <MetricTile label="Resultat" value={percentage(report.roi === null ? null : report.roi * 100)} detail={report.selections ? `${plural(report.selections, 'spel', 'spel')} i ${plural(report.selectionMatches, 'match', 'matcher')}` : 'Inga spel än'} tone={toneOf(report.roi)} />
          </div>
          <p>{report.reviewRequired ? 'Resultatet ser bra ut och ska granskas för hand.' : 'Ingen säker fördel mot oddset.'}{report.invalid > 0 && ` ${report.invalid} ogiltiga gissningar räknas inte.`}</p>
          <EvaluationChecks report={report} />
        </>
      ) : <p>Väntar på de första avgjorda matcherna.{report && report.pending > 0 && ` ${count(report.pending)} gissningar är inte avgjorda.`}</p>}
    </section>
  );
}

const STATUS_NAMES: Record<string, string> = {
  forward_test_only: 'Prövas på nya matcher', shadow_only: 'Körs i bakgrunden', shadow: 'Körs i bakgrunden', forward_test_exploratory: 'Extra test', forward_test_primary: 'Huvudtest',
};
const statusName = (value: string) => STATUS_NAMES[value] ?? value.replace(/[_-]+/g, ' ');

function Stored({ data }: { data: ModelResponse }) {
  const lists = [['Modeller', data.modelIds], ['Regler för spel', data.policyIds], ['Läge', [...new Set([...(data.modelStatuses ?? []), ...(data.policyStatuses ?? [])].map(statusName))]]] as const;
  return (
    <details className="evaluation-checks">
      <summary>Vad som finns sparat</summary>
      <div className="old-stored">
        <p>{count(data.scoreCount)} gissningar och {count(data.forwardSelectionCount)} spel, varav {count(data.settledForwardCount)} är avgjorda och {count(data.officialClvCount)} har ett sista odds. Att de är många bevisar inget.</p>
        {lists.map(([name, values]) => values.length > 0 && <div key={name}><h3>{name}</h3><ul>{values.map((value) => <li key={value}>{value}</li>)}</ul></div>)}
      </div>
    </details>
  );
}

export function ModelPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const query = formulaPerformanceQueryFromSearch(searchParams);
  const performance = useFormulaPerformance(query);
  const model = useModel();
  const limit = query.limit ?? 50;
  const offset = query.offset ?? 0;
  const change = (key: string, value: string) => setSearchParams(patchSearchParams(searchParams, { [key]: value }, { resetOffset: true }));
  const data = performance.data;
  const everyFormula = data && offset === 0 && !data.page.hasMore;
  const plus = data?.groups.filter((group) => (group.roiPct ?? 0) > 0).length ?? 0;
  const waiting = data ? data.summary.shadowBets - data.summary.settledBets : 0;

  return (
    <div className="page-stack formula-performance-page">
      <PageHeader eyebrow="Äldre modeller" title="Modell & proof" subtitle="Så har de äldre modellerna och formlerna gått på nya matcher. Alla spel är på papper. Dagens modeller finns under Modell." />

      {performance.isLoading ? <StateNotice state="loading" title="Hämtar modellerna" detail="Det tar bara ett ögonblick." />
        : performance.isError || !data ? <StateNotice state="failed" title="Modellerna kunde inte hämtas" detail="Försök igen om en stund." />
          : (
            <>
              {data.policyReview && <PolicyReview data={data.policyReview} />}
              {data.adaptive && <LearningTest data={data.adaptive} />}
              {data.shotCalibration && <LearningTest data={data.shotCalibration} />}
              <section className="old-model" aria-labelledby="formula-heading">
                <h2 id="formula-heading">Alla äldre formler</h2>
                <p>
                  {everyFormula && data.groups.length > 1 && data.summary.settledBets > 0 && `${plus === 0 ? 'Ingen' : plus} av ${data.groups.length} formler går plus${searchParams.size ? ' i det här urvalet' : ''}. `}
                  Samma odds räknas en gång för varje formel och tid, så spelen är många fler än matcherna.
                </p>
                <div className="metric-tile-grid metric-tile-grid--3 old-totals" role="group" aria-label="Alla formler tillsammans">
                  <MetricTile label="Avgjorda spel" value={count(data.summary.settledBets)} detail={waiting > 0 ? `${count(waiting)} spel väntar` : `I ${plural(data.summary.uniqueSettledMatches, 'match', 'matcher')}`} />
                  <MetricTile label="Resultat" value={percentage(data.summary.roiPct)} detail={data.summary.roiPct === null ? 'Inga avgjorda spel' : `${count(data.summary.wins)} vunna · ${count(data.summary.losses)} förlorade`} tone={toneOf(data.summary.roiPct)} />
                  <MetricTile label="Mot sista oddset" value={percentage(data.summary.averageClvPct)} detail={data.summary.averageClvPct === null || data.summary.clvBeatRatePct === null ? 'Väntar på oddset strax före start' : `Slog det ${Math.round(data.summary.clvBeatRatePct)} % av gångerna`} tone={toneOf(data.summary.averageClvPct)} />
                </div>
                <Choice label="Vad som räknas" value={query.mode ?? 'positive_ev'} onChange={(value) => change('mode', value)} options={[['positive_ev', 'Bara spel den tror på'], ['all_scores', 'Allt den har räknat på']]} />
                <details className="matchup-filter-panel">
                  <summary><span><SlidersHorizontal size={15} aria-hidden="true" />Filter</span><ChevronDown size={15} aria-hidden="true" /></summary>
                  <FormulaPerformanceFilters query={query} facets={data.facets} pageLimit={limit} onChange={change} onPageLimitChange={(value) => change('limit', String(value))} />
                </details>
                {data.groups.length ? <FormulaPerformanceTable groups={data.groups} /> : <StateNotice state="empty" title="Inga formler matchar" detail="Ändra filtret för att se andra." />}
                {(offset > 0 || data.page.hasMore) && <PaginationBar offset={offset} limit={limit} total={offset + data.groups.length + (data.page.hasMore ? 1 : 0)} hasMore={data.page.hasMore} onPageChange={(value) => setSearchParams(patchSearchParams(searchParams, { offset: value }))} />}
                <p className="habit-note">Resultat är vad man hade fått med lika stor insats på varje spel. Fel i snitt visar hur långt chanserna låg från det som hände (Brier). Lägre är bättre, och den som alltid gissar 50 % får 0,25.</p>
              </section>
            </>
          )}

      {model.isError ? <StateNotice state="failed" title="Det sparade kunde inte läsas" detail="Försök igen om en stund." /> : model.data && <Stored data={model.data} />}
    </div>
  );
}

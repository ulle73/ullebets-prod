import { Activity, BrainCircuit, GitBranch, Scale, ShieldCheck, Target, TrendingUp } from 'lucide-react';
import { useSearchParams } from 'react-router-dom';
import { FormulaPerformanceFilters } from '../components/FormulaPerformanceFilters';
import { FormulaPerformanceTable } from '../components/FormulaPerformanceTable';
import { MetricTile } from '../components/MetricTile';
import { PageHeader } from '../components/PageHeader';
import { PaginationBar } from '../components/PaginationBar';
import { StateNotice } from '../components/StateNotice';
import { formulaPerformanceQueryFromSearch } from '../data/formula-performance-query';
import { useFormulaPerformance, useModel } from '../data/queries';
import { patchSearchParams } from '../data/workflow-query';
import type { FormulaPerformanceQuery } from '../data/api';
import type { FormulaPerformanceResponse, ModelResponse } from '../domain/types';


function humanizeStatus(value: string): string {
  const normalized = value.trim().replace(/[_-]+/g, ' ').replace(/\s+/g, ' ').toLocaleLowerCase('sv-SE');
  return normalized ? `${normalized[0]?.toLocaleUpperCase('sv-SE') ?? ''}${normalized.slice(1)}` : 'Okänd status';
}

function percentage(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—';
  const prefix = value > 0 ? '+' : value < 0 ? '−' : '';
  const digits = value !== 0 && Math.abs(value) < 0.05 ? 4 : 1;
  return `${prefix}${Math.abs(value).toLocaleString('sv-SE', { minimumFractionDigits: 1, maximumFractionDigits: digits })} %`;
}

function units(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—';
  const prefix = value > 0 ? '+' : value < 0 ? '−' : '';
  return `${prefix}${Math.abs(value).toLocaleString('sv-SE', { maximumFractionDigits: 2 })} u`;
}

function PolicyReview({ data }: { data: NonNullable<FormulaPerformanceResponse['policyReview']> }) {
  return (
    <section className="runtime-proof adaptive-evidence" aria-labelledby="policy-review-heading">
      <div className="section-heading">
        <div>
          <p className="eyebrow">Alla matcher oavsett filter · {new Date(data.asOf).toLocaleString('sv-SE', { timeZone: 'Europe/Stockholm', dateStyle: 'short', timeStyle: 'short' })}</p>
          <h2 id="policy-review-heading">Förregistrerade strategier på nya matcher</h2>
        </div>
      </div>
      <p className="proof-caveat">
        {data.passed} av {data.evaluated} strategier klarar kraven. Här visas huvudstrategin och dess förvalda utmanare.
        {' '}Intervallet för ROI tar hänsyn till att flera spel kan gälla samma match.
      </p>
      <div className="policy-comparison">
        {data.policies.map((row) => (
          <article key={row.id}>
            <h3>{row.label}</h3>
            <strong className={row.roiPct !== null && row.roiPct < 0 ? 'is-negative' : ''}>ROI {percentage(row.roiPct)}</strong>
            <p>{row.settled} rättade spel på {row.matches} matcher</p>
            <p>95 % intervall {percentage(row.lowPct)} till {percentage(row.highPct)}</p>
            <p>{row.official === null ? 'Väntar på ny kontroll av CLV' : `CLV ${percentage(row.meanClvPct)} · ${row.official} av ${row.selected} val med officiell closing`}</p>
          </article>
        ))}
      </div>
    </section>
  );
}

type Evaluation = NonNullable<NonNullable<FormulaPerformanceResponse['adaptive']>['evaluation']>;

function EvaluationChecks({ report }: { report: Evaluation }) {
  const { gates, earlier, official, roiLower95, adjustedP } = report;
  if (!gates) return null;
  const coverage = earlier && official != null
    ? `${official} av ${earlier} tidigare priser har officiell CLV.`
    : 'Inga tidigare priser att jämföra ännu.';
  const confidence = roiLower95 != null && adjustedP != null
    ? `Nedre gräns ${percentage(100 * roiLower95)}. Justerat p-värde ${adjustedP.toLocaleString('sv-SE', { maximumSignificantDigits: 4 })}.`
    : 'För litet underlag för ett intervall.';
  const checks = [
    [gates.sample, 'Underlag', `${report.selections} av minst 300 rättade +EV-priser på ${report.selectionMatches} av minst 150 matcher.`],
    [gates.brier, 'Träffsäkerhet', 'Modellens Brier-värde ska vara lägre än alla jämförelsevärden.'],
    [gates.closing, 'Stängningsodds', `${coverage} Minst 80 % krävs och snittet ska vara positivt.`],
    [gates.roi, 'Avkastning', `${confidence} Den nedre 95-procentsgränsen för ROI ska vara positiv och justerat p-värde under 0,05.`],
    [gates.integrity, 'Datakvalitet', `${report.invalid} ogiltiga prognoser. Kravet är noll.`],
  ] as const;
  return (
    <details className="evaluation-checks">
      <summary>Villkor för granskning · {checks.filter(([passed]) => passed).length} av {checks.length} uppfyllda</summary>
      <ul>{checks.map(([passed, name, description]) => (
        <li key={name}>
          <strong>{name}</strong>
          <span className={passed ? 'is-passed' : undefined}>{passed ? 'Uppfyllt' : 'Ej uppfyllt'}</span>
          <p>{description}</p>
        </li>
      ))}</ul>
    </details>
  );
}

function AdaptiveEvidence({ data }: { data: NonNullable<FormulaPerformanceResponse['adaptive']> }) {
  const report = data.evaluation;
  const shots = data.v6Weight === null;
  const heading = shots ? 'shot-heading' : 'adaptive-heading';
  const time = (iso: string) => new Date(iso).toLocaleString('sv-SE', {
    timeZone: 'Europe/Stockholm', dateStyle: 'short', timeStyle: 'short',
  });
  const brier = (score: number | null) => score?.toLocaleString('sv-SE', {
    minimumFractionDigits: 4, maximumFractionDigits: 4,
  }) ?? '—';
  const weight = (value: number) => value.toLocaleString('sv-SE', {
    style: 'percent', maximumFractionDigits: 2,
  });
  return (
    <section className="runtime-proof adaptive-evidence" aria-labelledby={heading}>
      <div className="section-heading">
        <div>
          <p className="eyebrow">Skuggtest · {shots ? 'Skott och skott på mål' : 'Hörnor på halvlinor'} · Alla matcher oavsett filter</p>
          <h2 id={heading}>{shots ? 'Skottmodellen mot oddset' : 'Självlärande modell mot marknaden'}</h2>
        </div>
      </div>
      <p className="proof-caveat">
        Senaste träningen {time(data.fittedAt)} byggde på {data.trainingRows} prognoser från {data.trainingMatches} matcher.
        {data.v6Weight === null
          ? ' Bara överoddset finns. Vi jämför laghistorik och V6 med en kontrollmodell som bara använder odds och skottyp. Brytpunkten är 1 delat med oddset och innehåller spelbolagets marginal.'
          : ` V6 väger ${weight(data.v6Weight)} och marknaden ${weight(1 - data.v6Weight)} efter avdrag för spelbolagets marginal.`}
        {data.v6Weight === 0 && ' Modellen ger just nu samma sannolikhet som marknaden.'}
        {shots && !data.trainedStats?.includes('totalShots') && ' Totalt antal skott väntar på rättade prognoser med laghistorik.'}
        {shots && !data.trainedStats?.includes('shotsOnGoal') && ' Skott på mål väntar på rättade prognoser med laghistorik.'}
      </p>
      {report && report.pairedRows > 0 ? (
        <>
          <div className="formula-performance-summary">
            <MetricTile label="Rättade prognoser" value={report.pairedRows} detail={`${report.pairedMatches === 1 ? '1 match' : report.pairedMatches + ' unika matcher'} · ${report.pending} väntar`} />
            <MetricTile label="Brier för modellen" value={brier(report.brier.adaptive)} detail={shots
              ? `Kontroll ${brier(report.brier.control ?? null)} · Brytpunkt ${brier(report.brier.market)} · V6 ${brier(report.brier.v6)}`
              : `Marknaden ${brier(report.brier.market)} · V6 ${brier(report.brier.v6)}`} />
            <MetricTile label="Rättade +EV-priser" value={report.selections} detail={[
              report.selectionMarkets == null ? null : report.selectionMarkets === 1 ? '1 spelmarknad' : `${report.selectionMarkets} spelmarknader`,
              report.selectionMatches === 1 ? '1 match' : `${report.selectionMatches} matcher`,
            ].filter(Boolean).join(' · ')} />
            <MetricTile label="ROI för skuggspel" value={percentage(report.roi === null ? null : report.roi * 100)} detail={`Officiell CLV ${percentage(report.meanClvPct)}`} />
          </div>
          <p className="proof-caveat">
            {report.selectionMarkets != null && report.selections > report.selectionMarkets &&
              'ROI räknar varje positivt EV-pris som ett virtuellt spel. Flera priser gäller samma utfall. '}
            Utvärderad {time(report.asOf)} på nya matcher. Varje match väger lika i Brier-måttet. Lägre är bättre.
            {report.invalid > 0 && ` Ogiltiga observationer i kontrollen ${report.invalid}.`}
            {report.reviewRequired ? ' Resultatet kräver manuell granskning.' : ' Ingen statistiskt säkerställd fördel mot marknaden.'}
          </p>
          <EvaluationChecks report={report} />
        </>
      ) : <p className="proof-caveat">
        Väntar på första utvärderingen av nya matcher.
        {report && report.pending > 0 && ` ${report.pending} prognoser väntar på rättning.`}
        {report && report.invalid > 0 && ` Ogiltiga observationer i kontrollen ${report.invalid}.`}
      </p>}
    </section>
  );
}

function RuntimeProof({ data }: { data: ModelResponse }) {
  const modelStatuses = data.modelStatuses ?? [];
  const policyStatuses = data.policyStatuses ?? [];
  return (
    <section className="runtime-proof" aria-labelledby="runtime-proof-title">
      <div className="section-heading">
        <div><p className="eyebrow">Registrerad produktion</p><h2 id="runtime-proof-title">Modell & proof</h2></div>
      </div>
      <p className="proof-caveat">Det här är driftstatus för de riktiga förregistrerade valen. Den hålls separat från den breda skuggjämförelsen ovan. Antal observationer är inte proof. Positiv forward-ROI eller CLV måste verifieras separat innan det får behandlas som evidens för framtida beslut.</p>
      <div className="metric-tile-grid metric-tile-grid--4">
        <MetricTile label="Modellscorer" value={data.scoreCount} detail="Registrerade scorer" icon={<Activity size={14} />} />
        <MetricTile label="Forward-val" value={data.forwardSelectionCount} detail="Förregistrerade observationer" tone="brand" icon={<GitBranch size={14} />} />
        <MetricTile label="Avgjorda forward" value={data.settledForwardCount} detail="Giltiga för utvärdering" />
        <MetricTile label="Officiell closing" value={data.officialClvCount} detail="T-10-mätningar" tone="good" icon={<ShieldCheck size={14} />} />
      </div>
      <div className="evidence-lanes">
        <article>
          <span className="evidence-lane__label">Modellstatus</span>
          {modelStatuses.length ? <div className="league-chip-grid">{modelStatuses.map((status) => <span className="status-badge status-badge--unproven" key={status}>{humanizeStatus(status)}</span>)}</div> : <p>Ingen registrerad modellstatus finns i läsvyn.</p>}
        </article>
        <article>
          <span className="evidence-lane__label evidence-lane__label--forward">Policystatus</span>
          {policyStatuses.length ? <div className="league-chip-grid">{policyStatuses.map((status) => <span className="status-badge status-badge--partial" key={status}>{humanizeStatus(status)}</span>)}</div> : <p>Ingen registrerad policystatus finns i läsvyn.</p>}
        </article>
      </div>
      <div className="runtime-proof__identities">
        <article>
          <span>Modeller</span>
          {data.modelIds.length ? <div className="league-chip-grid">{data.modelIds.map((id) => <span key={id}>{id}</span>)}</div> : <p>Inga modell-ID registrerade.</p>}
        </article>
        <article>
          <span>Policy-ID</span>
          {data.policyIds.length ? <div className="league-chip-grid">{data.policyIds.map((id) => <span key={id}>{id}</span>)}</div> : <p>Inga policy-ID registrerade.</p>}
        </article>
      </div>
    </section>
  );
}

export function ModelPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const readQuery = formulaPerformanceQueryFromSearch(searchParams);
  const performance = useFormulaPerformance(readQuery);
  const model = useModel();
  const limit = readQuery.limit ?? 50;
  const offset = readQuery.offset ?? 0;
  const changeFilter = (key: keyof FormulaPerformanceQuery, value: string) => {
    setSearchParams(patchSearchParams(searchParams, { [key]: value }, { resetOffset: true }));
  };

  return (
    <div className="page-stack formula-performance-page">
      <PageHeader
        eyebrow="Alla aktiva formler · immutable forward-journal"
        title="Modelljämförelse"
        subtitle="Varje giltig +EV-signal räknas som ett virtuellt 1u-spel vid exakt den tidpunkt oddset hämtades. Filtrera för att se var modellerna faktiskt fungerar bäst."
      />

      {performance.isLoading ? (
        <StateNotice state="loading" title="Läser modelljämförelsen" detail="Summerar skuggspel, rättning och closing utan att blanda in Auto-valen." />
      ) : performance.isError || !performance.data ? (
        <StateNotice state="failed" title="Modelljämförelsen kunde inte läsas" detail="Ingen lokal beräkning eller reserv-ROI visas när journal-API:t saknas." />
      ) : (
        <>
          {performance.data.policyReview && <PolicyReview data={performance.data.policyReview} />}
          {performance.data.adaptive && <AdaptiveEvidence data={performance.data.adaptive} />}
          {performance.data.shotCalibration && <AdaptiveEvidence data={performance.data.shotCalibration} />}
          <h2 className="formula-results-heading">Formler och modeller i valt urval</h2>
          <p className="formula-results-note">Här summeras virtuella spel från flera modeller och tidpunkter. Samma marknad kan räknas flera gånger.</p>
          <section className="formula-performance-summary" aria-label="Sammanfattning av formeljämförelsen">
            <MetricTile label="Virtuella +EV-spel" value={performance.data.summary.shadowBets} detail={`${performance.data.summary.observations} scorer · ${performance.data.summary.uniqueMatches} matcher`} tone="brand" icon={<BrainCircuit size={14} />} />
            <MetricTile label="Rättade spel" value={performance.data.summary.settledBets} detail={`${performance.data.summary.wins} vunna · ${performance.data.summary.losses} förlorade · ${performance.data.summary.pushes} push`} icon={<Scale size={14} />} />
            <MetricTile label="P/L och ROI" value={percentage(performance.data.summary.roiPct)} detail={performance.data.summary.roiPct === null ? `${performance.data.summary.shadowBets - performance.data.summary.settledBets} öppna 1u-spel väntar på rättning` : `${units(performance.data.summary.pnlUnits)} på ${units(performance.data.summary.stakeUnits)}`} tone={performance.data.summary.roiPct === null ? 'neutral' : performance.data.summary.roiPct >= 0 ? 'good' : 'bad'} icon={<TrendingUp size={14} />} />
            <MetricTile label="Officiell CLV" value={percentage(performance.data.summary.averageClvPct)} detail={performance.data.summary.averageClvPct === null ? 'Väntar på officiell T-10-closing' : `${percentage(performance.data.summary.clvBeatRatePct)} slår closing · ${performance.data.summary.officialClvObservations} obs`} tone={performance.data.summary.averageClvPct === null ? 'neutral' : performance.data.summary.averageClvPct >= 0 ? 'good' : 'bad'} icon={<Target size={14} />} />
          </section>

          <FormulaPerformanceFilters query={readQuery} facets={performance.data.facets} onChange={changeFilter} />

          <div className="formula-performance-explainer" role="note">
            <div><strong>Underlag före topplista.</strong><span>Raderna sorteras efter rättade spel och unika matcher, inte efter högst ROI.</span></div>
            <div><strong>CLV mäter priset.</strong><span>Positiv CLV betyder att oddset var bättre än den officiella T-10-closinglinan.</span></div>
            <div><strong>Kalibrering mäter sannolikheten.</strong><span>Brier visar hur väl sannolikheterna är kalibrerade. Lägre är bättre.</span></div>
          </div>

          {performance.data.groups.length ? (
            <FormulaPerformanceTable groups={performance.data.groups} />
          ) : (
            <StateNotice state="empty" title="Inga formelresultat matchar filtret" detail="Ändra formel, statkey, scope, period eller checkpoint. Inga värden fylls i artificiellt." />
          )}
          {performance.data.groups.length ? (
            <PaginationBar
              offset={offset}
              limit={limit}
              total={offset + performance.data.groups.length + (performance.data.page.hasMore ? 1 : 0)}
              hasMore={performance.data.page.hasMore}
              onPageChange={(value) => setSearchParams(patchSearchParams(searchParams, { offset: value }))}
            />
          ) : null}
        </>
      )}

      {model.isLoading ? (
        <StateNotice state="loading" title="Läser registrerad runtime" detail="Hämtar modell- och policystatus." />
      ) : model.isError || !model.data ? (
        <StateNotice state="failed" title="Runtime-status kunde inte läsas" detail="Skuggjämförelsen används inte som ersättning för saknad forward-status." />
      ) : <RuntimeProof data={model.data} />}
    </div>
  );
}

import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { renderApp } from '../test/render-app';


const dashboard = {
  selectedDate: '2026-08-23',
  timezone: 'Europe/Stockholm',
  generatedAt: '2026-08-23T10:00:00Z',
  matchupSource: 'missing',
  matches: [],
  matchups: [],
};

const formulaPerformance = {
  generatedAt: '2026-08-23T10:00:00Z',
  mode: 'positive_ev',
  summary: {
    formulaId: null, formulaLabel: null, formulaFamily: null,
    observations: 80, shadowBets: 80, settled: 40, settledBets: 40,
    uniqueMatches: 30, uniqueSettledMatches: 25,
    wins: 25, losses: 15, pushes: 0,
    stakeUnits: 40, pnlUnits: 5, roiPct: 12.5,
    averagePredictedProbabilityPct: 57.2, averageEvPct: 8.1,
    calibrationObservations: 40, brierScore: 0.2214, logLoss: 0.6341,
    officialClvObservations: 32, averageClvPct: 2.4,
    beatClosingLine: 19, clvBeatRatePct: 59.4, evidenceLevel: 'growing',
  },
  facets: {
    formulas: [{ value: 'js:evPct', label: 'Basformel', count: 80 }],
    families: [{ value: 'heuristic', label: 'heuristic', count: 80 }],
    stats: [{ value: 'cornerKicks', label: 'cornerKicks', count: 80 }],
    scopes: [{ value: 'total', label: 'total', count: 80 }],
    periods: [{ value: 'ALL', label: 'ALL', count: 80 }],
    directions: [{ value: 'over', label: 'over', count: 80 }],
    leagues: [{ value: 'premier-league', label: 'Premier League', count: 80 }],
    checkpoints: [{ value: 'T_MINUS_2H', label: 'T_MINUS_2H', count: 80 }],
  },
  page: { limit: 50, offset: 0, hasMore: false },
  groups: [{
    formulaId: 'js:evPct', formulaLabel: 'Basformel', formulaFamily: 'heuristic',
    observations: 80, shadowBets: 80, settled: 40, settledBets: 40,
    uniqueMatches: 30, uniqueSettledMatches: 25,
    wins: 25, losses: 15, pushes: 0,
    stakeUnits: 40, pnlUnits: 5, roiPct: 12.5,
    averagePredictedProbabilityPct: 57.2, averageEvPct: 8.1,
    calibrationObservations: 40, brierScore: 0.2214, logLoss: 0.6341,
    officialClvObservations: 32, averageClvPct: 2.4,
    beatClosingLine: 19, clvBeatRatePct: 59.4, evidenceLevel: 'growing',
  }],
};

describe('formula performance', () => {
  it('separates prospective results from training and distinguishes zero selections from zero ROI', async () => {
    renderApp('/modell/gamla', {
      '/api/v1/dashboard': dashboard,
      '/api/v1/model': { modelIds: [], policyIds: [], scoreCount: 0 },
      '/api/v1/formula-performance': {
        ...formulaPerformance,
        policyReview: {
          asOf: '2026-12-20T16:16:00Z', passed: 0, evaluated: 20,
          policies: [{ id: 'v3', label: 'V3', settled: 709, matches: 247, selected: 737,
            roiPct: -15.13, lowPct: -24.56, highPct: -5.70, official: null, meanClvPct: null }],
        },
        shotCalibration: {
          fittedAt: '2026-12-20T16:00:00Z', trainingRows: 1000, trainingMatches: 120,
          v6Weight: null, trainedStats: ['shotsOnGoal'],
          evaluation: {
            asOf: '2026-12-20T16:13:00Z', pairedMatches: 1, pairedRows: 3,
            brier: { adaptive: 0.26, market: 0.25, v6: 0.27, control: 0.254 },
            selections: 3, selectionMarkets: 1, selectionMatches: 1, roi: 0.86, meanClvPct: -2.4,
            earlier: 2, official: 2, adjustedP: null, roiLower95: null,
            gates: { sample: false, brier: false, roi: false, closing: false, integrity: true },
            pending: 6, invalid: 0, reviewRequired: false,
          },
        },
        adaptive: {
          fittedAt: '2026-12-20T16:00:00Z', trainingRows: 5396, trainingMatches: 130, v6Weight: 0,
          evaluation: {
            asOf: '2026-12-20T16:13:00Z', pairedMatches: 1, pairedRows: 36,
            brier: { adaptive: 0.25266, market: 0.25266, v6: 0.2883 },
            selections: 0, selectionMatches: 0, roi: null, meanClvPct: null,
            pending: 522, invalid: 0, reviewRequired: false,
          },
        },
      },
    });
    const section = await screen.findByRole('region', { name: 'Självlärande modell mot marknaden' });
    expect(section).toHaveTextContent('5396 prognoser från 130 matcher');
    expect(section).toHaveTextContent('samma sannolikhet som marknaden');
    expect(section).toHaveTextContent('Marknaden 0,2527 · V6 0,2883');
    expect(section).toHaveTextContent('ROI för skuggspel—');
    expect(section).toHaveTextContent('Ingen statistiskt säkerställd fördel');
    const shots = screen.getByRole('region', { name: 'Skottmodellen mot oddset' });
    expect(shots).toHaveTextContent('Kontroll 0,2540 · Brytpunkt 0,2500 · V6 0,2700');
    expect(shots).toHaveTextContent('Totalt antal skott väntar');
    expect(shots).toHaveTextContent('1 spelmarknad · 1 match');
    expect(shots).toHaveTextContent('Flera priser gäller samma utfall');
    expect(shots).toHaveTextContent('1 av 5 uppfyllda');
    expect(shots).toHaveTextContent('2 av 2 tidigare priser har officiell CLV');
    expect(shots).toHaveTextContent('För litet underlag för ett intervall');
    expect(section).not.toHaveTextContent('Villkor för granskning');
    expect(shots).not.toHaveTextContent('samma sannolikhet som marknaden');
    const policy = screen.getByRole('region', { name: 'Förregistrerade strategier på nya matcher' });
    expect(policy).toHaveTextContent('0 av 20 strategier klarar kraven');
    expect(policy).toHaveTextContent('ROI −15,1 %');
    expect(policy).toHaveTextContent('Väntar på ny kontroll av CLV');
  });

  it('shows the simple comparison and sends URL-backed stat filters', async () => {
    const { fetchMock } = renderApp('/modell/gamla', {
      '/api/v1/dashboard': dashboard,
      '/api/v1/model': {
        modelIds: ['v6'], policyIds: ['policy-v6'], modelStatuses: ['shadow_only'],
        policyStatuses: ['shadow'], scoreCount: 80, forwardSelectionCount: 10,
        settledForwardCount: 5, officialClvCount: 4,
      },
      '/api/v1/formula-performance': formulaPerformance,
    });

    expect(await screen.findByRole('heading', { name: 'Modelljämförelse' })).toBeVisible();
    expect((await screen.findAllByText('+12,5 %')).length).toBeGreaterThan(0);
    expect(screen.getByText('Växande underlag')).toBeVisible();
    expect(screen.getByText('25 matcher')).toBeVisible();
    expect(screen.getByText('Brier visar hur väl sannolikheterna är kalibrerade. Lägre är bättre.')).toBeVisible();

    await userEvent.selectOptions(screen.getByLabelText('Statistik'), 'cornerKicks');
    await waitFor(() => {
      const urls = fetchMock.mock.calls.map(([input]) => (
        typeof input === 'string'
          ? input
          : input instanceof URL
            ? input.toString()
            : input.url
      ));
      expect(urls.some((url) => url.includes('/api/v1/formula-performance?') && url.includes('stat=cornerKicks'))).toBe(true);
    });
  });

  it('renders missing metrics as em dash instead of zero', async () => {
    const emptyMetric = structuredClone(formulaPerformance);
    emptyMetric.summary.roiPct = null as unknown as number;
    emptyMetric.summary.averageClvPct = null as unknown as number;
    emptyMetric.groups[0]!.roiPct = null as unknown as number;
    emptyMetric.groups[0]!.averageClvPct = null as unknown as number;
    renderApp('/modell/gamla', {
      '/api/v1/dashboard': dashboard,
      '/api/v1/model': { modelIds: [], policyIds: [], modelStatuses: [], policyStatuses: [], scoreCount: 0, forwardSelectionCount: 0, settledForwardCount: 0, officialClvCount: 0 },
      '/api/v1/formula-performance': emptyMetric,
    });

    expect((await screen.findAllByText('—')).length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText('40 öppna 1u-spel väntar på rättning')).toBeVisible();
    expect(screen.getByText('Väntar på officiell T-10-closing')).toBeVisible();
  });
});

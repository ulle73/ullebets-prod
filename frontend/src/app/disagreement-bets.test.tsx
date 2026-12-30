import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { CountSummary, DisagreementBet, DisagreementResponse } from '../domain/count-bets';
import { openFilters } from '../test/bet-toolbar';
import { renderApp } from '../test/render-app';

const none: CountSummary = { closed: 0, beatClose: 0, closeGain: null, bets: 0, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const bet: DisagreementBet = {
  id: 'd1', matchKey: 'm1', homeTeamKey: null, awayTeamKey: null, homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: '2026-12-30T20:00:00Z',
  stat: 'cornerKicks', stage: '1d', window: '1d', scope: 'home', side: 'over', line: 5.5, odds: 2.04, probability: 0.515, ev: 0.05, placedAt: '2026-12-29T19:50:00Z', minutesBefore: 1450,
  status: 'open', actual: null, profit: null, closingOdds: null, book: 'unibet', against: 'bet365', fairOdds: 1.94, otherOdds: 1.8, agrees218: true, agreesPinnacle: null, cornerLeague: false,
};
const data = (more: Partial<DisagreementResponse> = {}): DisagreementResponse => ({
  generatedAt: '2026-12-29T20:00:00Z', needed: 300, judged: 6, summary: { ...none, bets: 1 }, curve: [], counts: { pending: 1, settled: 0 }, bets: [bet], hasMore: false,
  groups: { unibet: { ...none, bets: 1 }, bet365: none, with218: { ...none, bets: 1 }, without218: none, withPinnacle: none, withoutPinnacle: none, oldLeagues: { ...none, bets: 1 }, cornerLeagues: none }, ...more,
});

describe('the model of bookmakers who disagree', () => {
  it('shows where to bet, what the other one thinks and who agrees', async () => {
    renderApp('/spel?visa=oense', { '/api/v1/bets/disagreement': data() });
    const row = await screen.findByRole('article', { name: 'Över 5,5 hörnor, Arsenal' });
    expect(row).toHaveTextContent('Pappersspel hos Unibet');
    expect(row).toHaveTextContent('Rätt odds enligt bet3651,94');
    expect(row).toHaveTextContent('+5,0 %');
    expect(within(row).getByText('Modell 218 håller med')).toBeInTheDocument();
    expect(row).not.toHaveTextContent('Pinnacle');
    expect(screen.getByText(/6 matcher jämförda, 0 av 300 spel rättade\. Modellen är inte bevisad/)).toBeInTheDocument();
    await openFilters();
    expect(screen.queryByRole('group', { name: 'Spelbolag' })).not.toBeInTheDocument();
  });

  it('splits graded bets by group and compares with the last odds', async () => {
    const won: DisagreementBet = { ...bet, status: 'won', actual: 7, profit: 1.04, closingOdds: 1.9, agreesPinnacle: false };
    const one: CountSummary = { ...none, bets: 1, settled: 1, won: 1, closed: 1, beatClose: 1, closeGain: 0.07, expectedEv: 0.05, roi: 1.04, profit: 1.04 };
    renderApp('/spel?visa=oense&klart=ja', { '/api/v1/bets/disagreement': data({ bets: [won], summary: one, groups: { ...data().groups, unibet: one }, counts: { pending: 0, settled: 1 } }) });
    const row = await screen.findByRole('article', { name: /Över 5,5 hörnor/ });
    expect(row).toHaveTextContent('Vi slog sista oddset: 2,04 mot 1,90.');
    expect(row).toHaveTextContent('7 hörnor');
    expect(within(row).getByText('Pinnacle håller inte med')).toBeInTheDocument();
    expect(screen.getByRole('row', { name: /Spel hos Unibet/ })).toHaveTextContent('1 av 1');
  });

  it('works the last odds out when bet365 has moved its line', async () => {
    const moved: DisagreementBet = { ...bet, book: 'bet365', status: 'won', actual: 7, profit: 1.04, closingMoved: { line: 6.5, odds: 1.62 } };
    renderApp('/spel?visa=oense&klart=ja', { '/api/v1/bets/disagreement': data({ bets: [moved], counts: { pending: 0, settled: 1 } }) });
    expect(await screen.findByText('bet365 flyttade gränsen från 5,5 till 6,5. Omräknat till vår gräns var sista oddset ungefär 1,62, mot våra 2,04.')).toBeInTheDocument();
  });

  it('has a model of its own for corners with Pinnacle as the judge', async () => {
    renderApp('/spel?visa=oense&domare=pinnacle&typ=totalShots', { '/api/v1/bets/pinnacle': data({ bets: [{ ...bet, against: 'pinnacle' }] }), '/api/v1/bets/disagreement': data({ bets: [] }) });
    expect(await screen.findByRole('article', { name: 'Över 5,5 hörnor, Arsenal' })).toHaveTextContent('Rätt odds enligt Pinnacle1,94');
    expect(screen.getByRole('heading', { name: 'Pinnacle som domare' })).toBeInTheDocument();
    expect(screen.getByRole('row', { name: /Modell 218 håller med/ })).toBeInTheDocument();
    expect(screen.queryByRole('row', { name: /Pinnacle håller med/ })).not.toBeInTheDocument();
    expect(screen.queryByText('Skott på mål')).not.toBeInTheDocument();
  });

  it('shows a league followed for corners only, without a link to a match page', async () => {
    renderApp('/spel?visa=oense', { '/api/v1/bets/disagreement': data({ bets: [{ ...bet, leagueName: 'League One', cornerLeague: true }] }) });
    expect(await screen.findByText('League One')).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /Arsenal/ })).not.toBeInTheDocument();
    expect(screen.getByRole('row', { name: /Nya ligor, bara hörnor/ })).toBeInTheDocument();
  });

  it('says when there is nothing yet', async () => {
    renderApp('/spel?visa=oense', { '/api/v1/bets/disagreement': data({ bets: [], judged: 0, summary: none }) });
    expect(await screen.findByText('Inga kommande spel just nu')).toBeInTheDocument();
    expect(screen.queryByRole('table')).not.toBeInTheDocument();
  });
});

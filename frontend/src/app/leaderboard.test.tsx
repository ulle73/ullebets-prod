import { fireEvent, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { LeaderResult, LeaderboardModel, LeaderboardResponse, StakeComparison } from '../domain/count-bets';
import { openFilters, shownView } from '../test/bet-toolbar';
import { renderApp } from '../test/render-app';

const none: LeaderResult = { bets: 0, settled: 0, won: 0, profit: null, roi: null };
const unstaked: StakeComparison = { bets: 0, staked: 0, flat: null, value: null, z: null };
const stakes = { profit: { bets: 120, staked: 150, flat: 0.079, value: 0.1, z: 0.8 }, worth: { bets: 90, staked: 110, flat: 0.031, value: 0.012, z: -1.1 } };
const early: LeaderboardModel = { ...none, model: 'locks', place: null, worth: { bets: 0, average: null, spread: null }, since: { settled: 0, bets: 0, average: null, spread: null }, verdict: { status: 'early', bets: null }, books: { unibet: none, bet365: { ...none, bets: 4 } }, stakes: { profit: unstaked, worth: unstaked } };
const first: LeaderboardModel = {
  model: 'bestPrice', place: 1, bets: 130, settled: 120, won: 70, profit: 9.5, roi: 0.079, close: { bets: 80, beat: 52, total: 4.4, average: 0.055 }, worth: { bets: 90, average: 0.031, spread: 0.02 }, since: { settled: 110, bets: 85, average: 0.03, spread: 0.02 }, verdict: { status: 'promising', bets: 100 },
  books: { unibet: { bets: 30, settled: 28, won: 15, profit: -1.25, roi: -0.04 }, bet365: { bets: 100, settled: 92, won: 55, profit: 10.75, roi: 0.12 } }, stakes,
};
const data = (models: LeaderboardModel[]): LeaderboardResponse => ({ generatedAt: '2027-01-20T10:00:00Z', begin: '2026-12-29T12:00:00Z', looks: [100, 300], placed: 30, models, stakes: { from: '2026-12-30T15:00:00Z', needed: 300, per: 0.1, most: 3, all: stakes, verdict: { status: 'early', bets: 42 } } });
const show = (models: LeaderboardModel[]) => renderApp('/spel?visa=topplista', { '/api/v1/bets/leaderboard': data(models) });

describe('the leaderboard', () => {
  it('shows the place, the verdict, the value and each bookmaker', async () => {
    show([first, { ...early, settled: 12, won: 5, bets: 12, profit: -2 }]);
    const row = await screen.findByRole('row', { name: /1\. Bästa pris/ });
    expect(row).toHaveTextContent('Lovandeefter 100 spel');
    expect(row).toHaveTextContent('+3,1 %± 2,0 %, 90 spel');
    expect(row).toHaveTextContent('+5,5 %52 av 80 spelihop +4,40 u');
    expect(row).toHaveTextContent('+9,50 u70 av 120 vunna');
    expect(within(row).getByText('−1,25 u')).toBeInTheDocument();
    expect(within(row).getByRole('link', { name: 'Bästa pris' })).toHaveAttribute('href', '/spel?visa=pris');
    expect(screen.getByRole('row', { name: /^Lås om oddset rör sig/ })).toHaveTextContent('För tidigtkommer efter 100 nya spel');
    // Bets graded before the common start show in the figures and count for nothing.
    expect(screen.getByRole('row', { name: /^Lås om oddset rör sig/ })).toHaveTextContent('−2,00 u5 av 12 vunna');
    expect(screen.queryByText(/Inget spel är rättat än/)).not.toBeInTheDocument();
  });

  it('says that nothing is graded yet, and that luck makes someone look good', async () => {
    show([early]);
    expect(await screen.findByText(/Inget spel är rättat än/)).toBeInTheDocument();
    expect(screen.getByRole('row', { name: /^Lås om oddset rör sig/ })).toHaveTextContent('4 väntar');
    expect(screen.getByText(/ser någon nästan alltid bra ut av ren tur/)).toBeInTheDocument();
    expect(screen.getByText(/från tis 29 dec\.? 13:00/)).toBeInTheDocument();
  });

  it('can show only the safer bets, without a verdict on them', async () => {
    const safer: LeaderboardModel = { ...first, model: 'average_218', place: null, verdict: null, settled: 6, won: 3, profit: 0.5 };
    const answers = { '/api/v1/bets/leaderboard': data([first]) };
    const { fetchMock } = renderApp('/spel?visa=topplista', answers);
    await screen.findByRole('row', { name: /1\. Bästa pris/ });
    answers['/api/v1/bets/leaderboard'] = data([safer]);
    fireEvent.click((await openFilters()).getByRole('button', { name: 'Bara säkrare' }));
    await screen.findAllByRole('row', { name: /^Modell 218/ });
    const row = within(screen.getByRole('table', { name: 'Topplistan' })).getByRole('row', { name: /^Modell 218/ });
    expect(row).toHaveTextContent('+0,50 u3 av 6 vunna');
    expect(within(row).getByRole('link')).toHaveAttribute('href', '/spel?bolag=unibet&styrka=sakrare');
    expect(screen.queryByRole('columnheader', { name: 'Dom' })).not.toBeInTheDocument();
    expect(screen.queryByText(/ren tur/)).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(expect.stringMatching(/leaderboard\?safe=1$/), expect.anything());
  });

  it('shows no comparison where there are no last odds, or the answer is an older one', async () => {
    const old = { ...first };
    delete old.close;
    show([{ ...early, close: { bets: 0, beat: 0, total: null, average: null } }, old]);
    expect(await screen.findByRole('row', { name: /^Lås om oddset rör sig/ })).not.toHaveTextContent('ihop');
    expect(screen.getByRole('row', { name: /1\. Bästa pris/ })).not.toHaveTextContent('ihop');
  });

  it('is green when our odds beat the last ones, red when they were worse and neither when they were the same', async () => {
    const close = (average: number) => ({ bets: 10, beat: 5, total: average * 10, average });
    show([{ ...first, close: close(0.02) }, { ...first, model: 'lineups', close: close(-0.02) }, { ...first, model: 'goals', close: close(0) }]);
    const cell = (name: string) => within(screen.getByRole('table', { name: 'Topplistan' })).getByRole('link', { name }).closest('tr')!.querySelector('[data-label="Slog sista oddset"]');
    await screen.findByRole('table', { name: 'Topplistan' });
    expect(cell('Bästa pris')).toHaveClass('is-won');
    expect(cell('Med startelvor')).toHaveClass('is-lost');
    expect(cell('Mål på bet365')).not.toHaveAttribute('class');
  });

  it('counts towards the verdict once new bets are graded', async () => {
    show([{ ...early, settled: 29, bets: 29, since: { settled: 12, bets: 12, average: 0, spread: 0.1 } }]);
    expect(await screen.findByRole('row', { name: /^Lås om oddset rör sig/ })).toHaveTextContent('För tidigt12 av 100 nya spel');
  });

  it('shows stakes by value beside flat stakes on the same bets', async () => {
    show([first, early]);
    const table = await screen.findByRole('table', { name: 'Fast insats mot insats efter värde' });
    const row = within(table).getByRole('row', { name: /^Bästa pris/ });
    expect(row).toHaveTextContent('Bästa pris120 rättade spel+7,9 %+10,0 %bättre+3,1 %+1,2 %sämre');
    // A model without graded bets has nothing to compare.
    expect(within(table).queryByRole('row', { name: /^Lås om oddset rör sig/ })).not.toBeInTheDocument();
    expect(within(table).getByRole('row', { name: /^Alla ihop/ })).toBeInTheDocument();
    expect(screen.getByText(/1 enhet för varje 10 % som modellen säger att spelet är värt, högst 3 enheter/)).toBeInTheDocument();
    expect(screen.getByText(/42 av 300 spel är räknade, från matcher efter ons 30 dec\.? 16:00/)).toHaveTextContent('För tidigt att säga.');
  });

  it('leaves the stakes out when nothing is graded', async () => {
    show([early]);
    await screen.findByText(/Inget spel är rättat än/);
    expect(screen.queryByRole('table', { name: /insats efter värde/ })).not.toBeInTheDocument();
  });

  it('has no choices that do nothing here', async () => {
    show([first]);
    expect(await screen.findByRole('table', { name: 'Topplistan' })).toBeInTheDocument();
    expect(shownView()).toBe('Topplistan');
    await openFilters();
    for (const name of ['Spelbolag', 'Modell', 'Typ av spel', 'När vi spelade']) expect(screen.queryByRole('group', { name })).not.toBeInTheDocument();
  });
});

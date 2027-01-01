import { fireEvent, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { LeaderResult, LeaderboardModel, LeaderboardResponse, StakeComparison } from '../domain/count-bets';
import { openFilters, pickView, shownView } from '../test/bet-toolbar';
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
    const cell = (label: string) => row.querySelector(`[data-label="${label}"]`);
    expect(cell('ROI')).toHaveTextContent(/^\+7,9 %120 spel$/);
    expect(cell('ROI')).toHaveClass('is-won');
    expect(cell('Unibet')).toHaveTextContent(/^−1,25 u−4,0 %$/);
    expect(cell('bet365')).toHaveTextContent(/^\+10,75 u\+12,0 %$/);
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
    expect(screen.getByRole('row', { name: /^Lås om oddset rör sig/ }).querySelector('[data-label="ROI"]')).toHaveTextContent(/^—$/);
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
    const row = within(screen.getByRole('table', { name: 'Alla modeller' })).getByRole('row', { name: /^Modell 218/ });
    expect(row).toHaveTextContent('+0,50 u3 av 6 vunna');
    expect(within(row).getByRole('link')).toHaveAttribute('href', '/spel?bolag=unibet&styrka=sakrare');
    expect(screen.queryByRole('columnheader', { name: 'Dom' })).not.toBeInTheDocument();
    expect(screen.queryByText(/ren tur/)).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(expect.stringMatching(/leaderboard\?safe=1$/), expect.anything());
  });

  it('can show one kind of bet at one bookmaker, without a verdict on them', async () => {
    const part: LeaderboardModel = { ...first, place: null, verdict: null, settled: 15, won: 8, profit: 1.5, roi: 0.1 };
    const answers = { '/api/v1/bets/leaderboard': data([first]) };
    const { fetchMock } = renderApp('/spel?visa=topplista', answers);
    await screen.findByRole('row', { name: /1\. Bästa pris/ });
    answers['/api/v1/bets/leaderboard'] = data([part, { ...part, model: 'teamTargets' }]);
    fireEvent.click((await openFilters()).getByRole('button', { name: 'Skott på mål' }));
    expect(await screen.findByText(/Här räknas bara spel på skott på mål\. Modeller utan sådana spel visas inte/)).toBeInTheDocument();
    expect(screen.getByRole('columnheader', { name: 'bet365' })).toBeInTheDocument();
    fireEvent.click((await openFilters()).getByRole('button', { name: 'bet365' }));
    expect(await screen.findByText(/Här räknas bara spel på skott på mål hos bet365/)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(expect.stringMatching(/leaderboard\?stat=shotsOnGoal&book=bet365$/), expect.anything());
    const table = screen.getByRole('table', { name: 'Alla modeller' });
    expect(within(table).getAllByRole('columnheader').map((head) => head.textContent)).toEqual(['Modell', 'Slog sista oddset', 'Värde utan avgift', 'ROI', 'Resultat']);
    expect(screen.queryByText(/ren tur/)).not.toBeInTheDocument();
    // The choice follows to a page that has it, and is left out where there is only one kind.
    expect(within(table).getByRole('link', { name: 'Bästa pris' })).toHaveAttribute('href', '/spel?visa=pris&typ=shotsOnGoal');
    expect(within(table).getByRole('link', { name: 'Skott på mål med lagform' })).toHaveAttribute('href', '/spel?visa=skott-pa-mal-lagform');
    fireEvent.click(screen.getByRole('button', { name: 'Ta bort filtret bet365' }));
    expect(await screen.findByRole('columnheader', { name: 'Unibet' })).toBeInTheDocument();
  });

  it('counts the same bets with another stake, beside one unit on each', async () => {
    const staking = { rule: 'eighthKelly' as const, start: 100, bank: 104.2, staked: 41.5, fall: 3.25, flatFall: 8, unstaked: 12, broke: null, flat: { profit: 9.5, roi: 0.079 } };
    const answers = { '/api/v1/bets/leaderboard': data([first]) };
    const { fetchMock } = renderApp('/spel?visa=topplista', answers);
    await screen.findByRole('row', { name: /1\. Bästa pris/ });
    expect(screen.getByRole('table', { name: 'Fast insats mot insats efter värde' })).toBeInTheDocument();
    answers['/api/v1/bets/leaderboard'] = data([{ ...first, place: null, verdict: null, profit: 4.2, roi: 0.101, staking }, { ...first, model: 'bet365', place: null, verdict: null, staking: { ...staking, unstaked: 0, broke: '2027-01-03T15:00:00Z' } }]);
    fireEvent.click((await openFilters()).getByRole('button', { name: /^Åttondels Kelly/ }));
    const row = await screen.findByRole('row', { name: /^Bästa pris/ });
    expect(row.querySelector('[data-label="ROI"]')).toHaveTextContent(/^\+10,1 %120 spel, 12 utan insats1 enhet på varje: \+7,9 %$/);
    expect(row.querySelector('[data-label="Resultat"]')).toHaveTextContent(/^\+4,20 u70 av 120 vunnastörsta fall 3,25 u$/);
    expect(screen.getByRole('row', { name: /^218 på bet365/ })).toHaveTextContent(/kassan räckte inte sön 3 jan/);
    expect(screen.getByText(/en åttondel av vad Kellys formel säger/)).toHaveTextContent('Insatsen gör aldrig ett dåligt spel bra.');
    expect(within(row).getByRole('link')).toHaveAttribute('href', '/spel?visa=pris&insats=eighthKelly');
    expect(fetchMock).toHaveBeenCalledWith(expect.stringMatching(/leaderboard\?stakes=eighthKelly$/), expect.anything());
    expect(screen.queryByRole('columnheader', { name: 'Dom' })).not.toBeInTheDocument();
    expect(screen.queryByRole('table', { name: 'Fast insats mot insats efter värde' })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /^Ta bort filtret Åttondels Kelly/ }));
    answers['/api/v1/bets/leaderboard'] = data([first]);
    expect(await screen.findByRole('columnheader', { name: 'Dom' })).toBeInTheDocument();
  });

  it('can show goals, and says so when no model has such bets', async () => {
    const { fetchMock } = renderApp('/spel?visa=topplista&typ=goals&bolag=unibet&sortera=unibet', { '/api/v1/bets/leaderboard': data([]) });
    expect(await screen.findByText('Ingen modell har sådana spel')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(expect.stringMatching(/leaderboard\?stat=goals&book=unibet$/), expect.anything());
  });

  it('starts with both bookmakers when it is opened from a page about one of them', async () => {
    const { fetchMock } = renderApp('/spel?bolag=bet365&typ=shotsOnGoal', { '/api/v1/bets/leaderboard': data([first]) });
    await pickView('Alla modeller');
    await screen.findByRole('table', { name: 'Alla modeller' });
    expect(fetchMock).toHaveBeenCalledWith(expect.stringMatching(/leaderboard\?stat=shotsOnGoal$/), expect.anything());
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
    const cell = (name: string) => within(screen.getByRole('table', { name: 'Alla modeller' })).getByRole('link', { name }).closest('tr')!.querySelector('[data-label="Slog sista oddset"]');
    await screen.findByRole('table', { name: 'Alla modeller' });
    expect(cell('Bästa pris')).toHaveClass('is-won');
    expect(cell('Med startelvor')).toHaveClass('is-lost');
    expect(cell('Mål på bet365')).not.toHaveAttribute('class');
  });

  it('sorts all models by any figure, in both directions, and keeps those with few bets apart', async () => {
    const row = (model: LeaderboardModel['model'], bets: number, average: number, profit: number): LeaderboardModel => ({ ...first, model, place: null, profit, settled: bets, close: { bets, beat: 1, total: bets * average, average } });
    show([{ ...row('average_218', 21, 0.09, -0.9), place: 1 }, row('pinnacle', 20, 0.03, -3.5), row('agreement', 1, 0.246, -1), row('lineups', 12, 0.05, 2), { ...early, close: { bets: 0, beat: 0, total: null, average: null } }]);
    const table = await screen.findByRole('table', { name: 'Alla modeller' });
    const names = () => within(table).getAllByRole('link').map((link) => link.textContent);
    expect(names()).toEqual(['Modell 218', 'Pinnacle som domare', 'Två håller med', 'Med startelvor', 'Lås om oddset rör sig']);
    expect(within(table).getByRole('row', { name: /^1\. Modell 218/ })).toBeInTheDocument();
    const head = () => within(table).getByRole('columnheader', { name: 'Slog sista oddset' });
    fireEvent.click(within(head()).getByRole('button'));
    // A place belongs to the usual order only.
    expect(within(table).queryByText(/^1\./)).not.toBeInTheDocument();
    // One lucky bet is not the best model.
    expect(names()).toEqual(['Modell 218', 'Med startelvor', 'Pinnacle som domare', 'Två håller med', 'Lås om oddset rör sig']);
    expect(head()).toHaveAttribute('aria-sort', 'descending');
    expect(within(table).getByText(/Färre än 10 spel/)).toBeInTheDocument();
    fireEvent.click(within(head()).getByRole('button'));
    expect(names()).toEqual(['Pinnacle som domare', 'Med startelvor', 'Modell 218', 'Två håller med', 'Lås om oddset rör sig']);
    // A sum is what it is, however few the bets. A model without one is last.
    fireEvent.change(screen.getByRole('combobox', { name: 'Sortera på' }), { target: { value: 'profit' } });
    expect(names()).toEqual(['Med startelvor', 'Modell 218', 'Två håller med', 'Pinnacle som domare', 'Lås om oddset rör sig']);
    expect(within(table).queryByText(/Färre än 10 spel/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Högst först' }));
    expect(names().at(-1)).toBe('Lås om oddset rör sig');
    expect(names()[0]).toBe('Pinnacle som domare');
  });

  it('sorts by ROI from its own column, with few graded bets apart', async () => {
    const row = (model: LeaderboardModel['model'], settled: number, roi: number): LeaderboardModel => ({ ...first, model, place: null, settled, roi, profit: settled * roi });
    show([row('bet365', 61, -0.124), row('average_218', 40, 0.195), row('tipsterD', 3, 0.743)]);
    const table = await screen.findByRole('table', { name: 'Alla modeller' });
    fireEvent.click(within(within(table).getByRole('columnheader', { name: 'ROI' })).getByRole('button'));
    expect(within(table).getAllByRole('link').map((link) => link.textContent)).toEqual(['Modell 218', '218 på bet365', 'Tipsterkopian D']);
    expect(within(table).getByText(/Färre än 10 spel/)).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: 'Sortera på' })).toHaveDisplayValue('ROI');
  });

  it('opens sorted from a link', async () => {
    renderApp('/spel?visa=topplista&sortera=roi&ordning=stigande', { '/api/v1/bets/leaderboard': data([{ ...first, roi: 0.1 }, { ...first, model: 'lineups', roi: -0.1 }]) });
    const table = await screen.findByRole('table', { name: 'Alla modeller' });
    expect(within(table).getAllByRole('link').map((link) => link.textContent)).toEqual(['Med startelvor', 'Bästa pris']);
    expect(screen.getByRole('combobox', { name: 'Sortera på' })).toHaveValue('roi');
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
    expect(await screen.findByRole('table', { name: 'Alla modeller' })).toBeInTheDocument();
    expect(shownView()).toBe('Alla modeller');
    await openFilters();
    for (const name of ['Modell', 'När vi spelade', 'Samma spel vid flera tider']) expect(screen.queryByRole('group', { name })).not.toBeInTheDocument();
  });
});

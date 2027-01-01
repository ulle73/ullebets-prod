import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { ClosingTip, CountBet, CountBetsResponse, PlusGroup, PlusLine, PlusResponse } from '../domain/count-bets';
import { openFilters, pickView } from '../test/bet-toolbar';
import { renderApp } from '../test/render-app';

const summary = { closed: 0, beatClose: 0, closeGain: null, bets: 1, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const open: CountBet = {
  id: 'a', model: 'count_model_v1', matchKey: 'm1', homeTeamKey: 'l:1', awayTeamKey: 'l:2', homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: '2026-12-26T20:00:00Z',
  stat: 'totalShots', stage: 'last', window: 'last', scope: 'home', side: 'over', line: 10.5, odds: 1.86, probability: 0.68, ev: 0.273, expected: 11.9, marketExpected: 10.3,
  placedAt: '2026-12-26T19:50:00Z', minutesBefore: 10, status: 'open', actual: null, profit: null, closingOdds: null,
};
const won: CountBet = { ...open, status: 'won', actual: 14, profit: 0.86 };
const cell = { ...summary, stat: 'totalShots' as const, stage: 'last' as const, weight: 0.47, trainedMatches: 954 };

const noTips = { tips: 0, pending: 0, beat: 0, same: 0, worse: 0, missing: 0, gain: null, roi: null };
const closing: CountBetsResponse['closing'] = { stats: [{ ...noTips, stat: 'totalShots' }, { ...noTips, stat: 'shotsOnGoal' }, { ...noTips, stat: 'cornerKicks' }], tips: [] };

const comparison: CountBetsResponse['comparison'] = { matches: 0, prices: 0, models: [{ ...summary, bets: 0, model: 'count_model_v1' }, { ...summary, bets: 0, model: 'average_218' }] };

function body(change: Partial<CountBetsResponse>): CountBetsResponse {
  return { generatedAt: '2026-12-26T19:51:00Z', model: { trainedAt: '2026-12-26T02:30:00Z' }, closing, comparison, summary, counts: { pending: 1, settled: 0 }, curve: [], cells: [cell], bets: [open], hasMore: false, ...change };
}

const requested = (fetchMock: ReturnType<typeof renderApp>['fetchMock']) => fetchMock.mock.calls.map(([input]) => (typeof input === 'string' ? input : input instanceof URL ? input.href : input.url));

describe('bets page', () => {
  it('puts matches that have started after those still to come', async () => {
    const started: CountBet = { ...open, id: 'b', matchKey: 'm0', homeTeamName: 'Leeds', status: 'waiting', startTime: '2026-12-26T12:00:00Z' };
    renderApp('/spel', { '/api/v1/bets': body({ bets: [started, open] }) });
    await screen.findByRole('heading', { name: 'Har börjat' });
    expect(screen.getAllByRole('article').map((card) => card.getAttribute('aria-label'))).toEqual(['Över 10,5 skott · Arsenal, Arsenal – Chelsea', 'Över 10,5 skott · Leeds, Leeds – Chelsea']);
  });

  it('opens on the bets and shows that a bet is registered before the match', async () => {
    renderApp('/spel', { '/api/v1/bets': body({}) });
    const card = await screen.findByRole('article', { name: 'Över 10,5 skott · Arsenal, Arsenal – Chelsea' });
    expect(card).toHaveTextContent(/Spelet lagt .*20:50/);
    // The day of the match stands on every card, so the day the bet was placed cannot be taken for it.
    expect(screen.getByRole('link', { name: /Arsenal – Chelsea/ })).toHaveTextContent(/Avspark\s*lör 26 dec\.? 21:00/);
    for (const text of ['Vi tror', '11,9', 'Unibet tror', '10,3', '+27,3 %']) expect(within(card).getByText(text)).toBeInTheDocument();
    expect(screen.queryByText(/T-30|closing|scope|V6/i)).not.toBeInTheDocument();
  });

  it('shows the outcome, what we expected and the result after grading', async () => {
    renderApp('/spel?visa=rattade&bolag=unibet&tid=last', { '/api/v1/bets': body({ bets: [won], counts: { pending: 0, settled: 1 }, summary: { ...summary, settled: 1, won: 1, expectedEv: 0.273, roi: 0.86, profit: 0.86 } }) });
    const card = await screen.findByRole('article', { name: /Över 10,5 skott/ });
    for (const text of ['Vi trodde', 'Unibet trodde', '14 skott', 'Vinst +0,86 u']) expect(within(card).getByText(text)).toBeInTheDocument();
    expect(within(screen.getByRole('table')).getByText('+0,86 u')).toBeInTheDocument();
    expect(within(card).getByRole('img')).toHaveAccessibleName('Gränsen är 10,5. Vi: 11,9. Unibet: 10,3. Utfall: 14.');
    expect(screen.getByText(/för få spel/)).toBeInTheDocument();
  });

  it('shows the stake of every bet and what the rule did to the bank', async () => {
    const staking = { rule: 'value' as const, start: 100, bank: 101.72, staked: 2, fall: 0, flatFall: 0, unstaked: 0, broke: null };
    const answer = body({ bets: [{ ...won, stake: 2, profit: 1.72 }], counts: { pending: 0, settled: 1 }, staking, summary: { ...summary, settled: 1, won: 1, expectedEv: 0.273, roi: 0.86, profit: 1.72, closed: 1, beatClose: 1, closeGain: 0.08, closeTotal: 0.16, closeSplit: { better: 1, near: 0, same: 0, worse: 0 } } });
    const { fetchMock } = renderApp('/spel?visa=rattade&bolag=unibet&insats=value', { '/api/v1/bets': answer });
    const card = await screen.findByRole('article', { name: /Över 10,5 skott/ });
    expect(within(card).getByText('Insats').parentElement).toHaveTextContent('Insats2,00 u');
    expect(within(screen.getByRole('table')).getByText('Insats 2,00 u')).toBeInTheDocument();
    expect(screen.getByText(/en kassa på 100 enheter har blivit 101,72/)).toBeInTheDocument();
    expect(screen.getByText('Ihop +0,16 u · +8,0 % i snitt')).toBeInTheDocument();
    expect(requested(fetchMock).some((url) => url.includes('/bets?') && url.includes('stakes=value'))).toBe(true);
    // The choice follows to another model, and the one that stakes by value itself has it as its start.
    await pickView('Självjusterande');
    expect(requested(fetchMock).filter((url) => url.includes('/bets/adaptive')).every((url) => !url.includes('stakes'))).toBe(true);
    expect((await openFilters()).getByRole('button', { name: 'Efter värde (modellens egen)' })).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click((await openFilters()).getByRole('button', { name: '1 enhet på varje' }));
    await waitFor(() => expect(requested(fetchMock).some((url) => url.includes('/bets/adaptive') && url.includes('stakes=flat'))).toBe(true));
  });

  it('shows whether a bet on the first price beat the last one', async () => {
    const bet: CountBet = { ...won, stage: 'first', window: '3d', minutesBefore: 5000, closingOdds: 1.72 };
    renderApp('/spel?visa=rattade&bolag=unibet', { '/api/v1/bets': body({ bets: [bet], counts: { pending: 0, settled: 1 }, summary: { ...summary, settled: 1, won: 1, closed: 1, beatClose: 1, closeGain: 0.081 } }) });
    expect((await screen.findByText('Vi slog sista oddset')).parentElement).toHaveTextContent('Vi slog sista oddset: 1,86 mot 1,72.');
    expect(screen.getByText('Vårt odds var +8,1 % mot det sista')).toBeInTheDocument();
  });

  it('colours the last odds by which way they went, with yellow for about the same, and counts them', async () => {
    const early: CountBet = { ...won, stage: 'first', window: '3d', minutesBefore: 5000, odds: 2.5 };
    const bets = [2.06, 2.55, 2.5, 2.75, null].map((closingOdds, i) => ({ ...early, id: `b${i}`, matchKey: `m${i}`, closingOdds }));
    const curve = [0.21, 0.19, 0.19, 0.1, 0.1].map((value, i) => ({ at: `2026-12-2${i}T15:00:00Z`, profit: i, expected: 0.1 * i, closing: value }));
    renderApp('/spel?visa=rattade', { '/api/v1/bets': body({ bets, curve, counts: { pending: 0, settled: 5 }, summary: { ...summary, settled: 5, won: 5, closed: 4, beatClose: 1, closeGain: 0.025, closeSplit: { better: 1, near: 1, same: 1, worse: 1 } } }) });
    const table = within((await screen.findAllByRole('table')).find((t) => t.querySelector('[data-label="Sista oddset"]'))!);
    const cells = table.getAllByRole('row').slice(1).map((row) => row.querySelector('[data-label="Sista oddset"]')!);
    expect(cells.map((cell) => [cell.textContent, cell.firstElementChild?.className ?? null])).toEqual([
      ['2,06 +21,4 %', 'close-better'], ['2,55 −2,0 %', 'close-near'], ['2,50 0,0 %', 'close-same'], ['2,75 −9,1 %', 'close-worse'], ['—', null]]);
    const tile = screen.getAllByText('Slog sista oddset')[0]!.closest('article')!;
    for (const text of ['1 av 4', '1 bättre', '1 typ samma', '1 lika', '1 sämre', 'Ihop +0,10 u · +2,5 % i snitt']) expect(within(tile).getByText(text)).toBeInTheDocument();
    expect(screen.getByRole('img', { name: /Mot sista oddset \+0,10 u/ })).toBeInTheDocument();
  });

  it('lists the same match at every time it was played', async () => {
    const early: CountBet = { ...open, id: 'b', stage: 'first', window: '3d', minutesBefore: 4980, line: 9.5, odds: 1.7 };
    renderApp('/spel', { '/api/v1/bets': body({ bets: [early, { ...open, id: 'c', stage: '2h', window: '2h', minutesBefore: 63 }] }) });
    const table = within(await screen.findByRole('table', { name: 'Spel vid varje tid' }));
    expect(table.getByRole('row', { name: /Första oddset.*83 tim före.*Över\s9,5.*1,70/ })).toBeInTheDocument();
    expect(table.getByRole('row', { name: /2 timmar före.*63 min före.*Över\s10,5.*1,86/ })).toBeInTheDocument();
    expect(screen.getByText('Lagt 2 gånger, på olika gränser')).toBeInTheDocument();
    // Only the newest bet is shown in full.
    expect(screen.getAllByRole('article')).toHaveLength(1);
  });

  it('sums up the odds we took when the bet was the same every time', async () => {
    renderApp('/spel', { '/api/v1/bets': body({ bets: [{ ...open, id: 'b', stage: 'first', window: '3d', minutesBefore: 4980, odds: 1.7 }, { ...open, id: 'c', stage: '2h', window: '2h', minutesBefore: 63 }] }) });
    expect(await screen.findByText('Lagt 2 gånger, odds 1,70–1,86')).toBeInTheDocument();
  });

  it('opens on model 218 and can show one time and the other model', async () => {
    const { fetchMock } = renderApp('/spel', { '/api/v1/bets': body({ bets: [{ ...open, minutesBefore: 29 }] }) });
    expect(await screen.findByText(/^Spelet lagt /)).toBeInTheDocument();
    const filters = await openFilters();
    fireEvent.click(filters.getByRole('button', { name: /Sista oddset/ }));
    fireEvent.click(filters.getByRole('button', { name: 'Hörnor' }));
    await waitFor(() => expect(requested(fetchMock)).toContain('/api/v1/bets?stat=cornerKicks&stage=last&model=average_218&status=pending&limit=50'));
    await pickView('Dagens modell');
    await waitFor(() => expect(requested(fetchMock)).toContain('/api/v1/bets?stat=cornerKicks&stage=last&model=count_model_v1&status=pending&limit=50'));
  });

  it('shows how often the closing model beat the closing odds', async () => {
    const tip: ClosingTip = { ...open, id: 'c', stat: 'cornerKicks', scope: 'all', line: 9.5, odds: 1.9, closingOdds: 1.8, minutesBefore: 4980, profit: 0.9, status: 'beat' };
    const stats = closing.stats.map((row) => (row.stat === 'cornerKicks' ? { ...row, tips: 125, pending: 120, beat: 3, same: 1, worse: 1, gain: 0.02 } : row));
    renderApp('/spel', { '/api/v1/bets': body({ closing: { stats, tips: [tip, { ...tip, id: 'd', closingOdds: null, profit: null, status: 'open' }] } }) });
    await pickView('Mot stängningsoddset');
    const corners = within(await screen.findByRole('region', { name: 'Hörnor mot stängningsoddset' }));
    for (const text of ['60 %', '3 av 5 tips slog stängningsoddset', 'För få tips för att dra slutsatser.', '68 %', '102 av 151 tips slog stängningsoddset']) expect(corners.getByText(text)).toBeInTheDocument();
    const table = () => within(screen.getByRole('table', { name: 'Tips mot stängningsoddset' }));
    expect(table().getByRole('row', { name: /Väntar/ })).toBeInTheDocument();
    expect(table().queryByRole('row', { name: /Slog/ })).not.toBeInTheDocument();
    expect(screen.getByText('Här visas de 1 närmaste av 120.')).toBeInTheDocument();
    // However many tips wait, the graded ones have a list of their own.
    fireEvent.click(screen.getByRole('button', { name: 'Rättade (5)' }));
    expect(table().getByRole('row', { name: /Över 9,5 hörnor.*1,90.*1,80.*\+5,6 %.*Slog/ })).toBeInTheDocument();
    expect(table().queryByRole('row', { name: /Väntar/ })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Kommande (120)' })).toBeInTheDocument();
    await openFilters();
    expect(screen.queryByRole('group', { name: 'När vi spelade' })).not.toBeInTheDocument();
  });

  it('adds up how much the closing odds were beaten, for the chosen kind of bet', async () => {
    const at = '2026-12-26T15:00:00Z';
    const answers = { '/api/v1/bets': body({ closing: { ...closing, curve: { stat: null, points: [{ at, total: 0.05 }, { at, total: 0.03 }, { at, total: 0.12 }] } } }) };
    const { fetchMock } = renderApp('/spel?visa=stangning', answers);
    const curve = within(await screen.findByRole('figure', { name: 'Ihopräknat mot stängningsoddset' }));
    expect(curve.getByText('Alla typer av spel, ihopräknat')).toHaveTextContent('+12,0 %');
    expect(curve.getByText('I snitt per tips')).toHaveTextContent('+4,0 %');
    expect(curve.getByText('3 rättade tips')).toBeInTheDocument();
    answers['/api/v1/bets'] = body({ closing: { ...closing, curve: { stat: 'cornerKicks', points: [{ at, total: 0.05 }, { at, total: -0.02 }] } } });
    fireEvent.click((await openFilters()).getByRole('button', { name: 'Hörnor' }));
    expect(await screen.findByText('Hörnor, ihopräknat')).toHaveTextContent('−2,0 %');
    expect(requested(fetchMock).some((url) => url.includes('stat=cornerKicks'))).toBe(true);
  });

  it('explains an empty list and a failed request in plain words', async () => {
    renderApp('/spel', { '/api/v1/bets': body({ bets: [], counts: { pending: 0, settled: 0 } }) });
    expect(await screen.findByText('Inga kommande spel just nu')).toBeInTheDocument();
  });

  it('shows a failure instead of an empty list', async () => {
    renderApp('/spel');
    expect(await screen.findByText('Spelen kunde inte hämtas')).toBeInTheDocument();
  });

  it('summarises every kind of bet on the model page', async () => {
    renderApp('/modell', { '/api/v1/bets': body({}) });
    const table = within(await screen.findByRole('region', { name: 'Skott' }));
    expect(table.getByRole('row', { name: /Sista oddset/ })).toHaveTextContent('0 av 300');
    expect(screen.getByRole('region', { name: 'Skott mot stängningsoddset' })).toHaveTextContent('Inga jämförda tips än.');
    expect(table.getByText(/Litar på vår statistik/)).toHaveTextContent('47 % vid sista oddset');
  });

  it('shows how the odds have moved with our bet marked', async () => {
    const key = 'm1|totalShots|home|ALL|10.5';
    const prices = { matchKey: 'm1', eventUrl: null, earlier: { home: [], away: [] }, lines: { [key]: { links: {}, history: [['2026-12-24T09:00:00+00:00', 2, null], ['2026-12-26T19:48:00+00:00', 1.86, null], ['2026-12-26T19:55:00+00:00', 1.8, null]] } } };
    renderApp('/spel', { '/api/v1/prices/m1': prices, '/api/v1/bets': body({}) });
    fireEvent.click(await screen.findByRole('button', { name: 'Odds 1,86. Visa hur det rört sig' }));
    const panel = within(await screen.findByRole('dialog', { name: /Så har oddset rört sig/ }));
    expect(await panel.findByText('2,00 → 1,80')).toBeInTheDocument();
    expect(panel.getByText('−10,0 %')).toBeInTheDocument();
    expect(panel.getByRole('row', { name: /20:48.*Här spelade vi.*1,86/ })).toBeInTheDocument();
    fireEvent.keyDown(document, { key: 'Escape' });
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  });

  it('compares the two models on the prices both have judged', async () => {
    const models: CountBetsResponse['comparison']['models'] = [
      { ...summary, model: 'count_model_v1', bets: 9, settled: 4, won: 2, roi: -0.1, profit: -0.4, expectedEv: 0.05 }, { ...summary, model: 'average_218', bets: 2, settled: 1, won: 1, roi: 0.9, profit: 0.9, expectedEv: 0.08 }];
    renderApp('/modell', { '/api/v1/bets': body({ comparison: { matches: 6, prices: 40, models } }) });
    expect(await screen.findByRole('row', { name: /Dagens modell 9 4 \+5,0 % −10,0 % −0,40 u/ })).toBeInTheDocument();
    expect(screen.getByRole('row', { name: /Modell 218 2 1 \+8,0 % \+90,0 % \+0,90 u/ })).toBeInTheDocument();
    expect(screen.getAllByRole('rowheader').slice(0, 2).map((row) => row.textContent)).toEqual(['Modell 218', 'Dagens modell']);
    expect(screen.getByText(/40 st i 6 matcher/)).toBeInTheDocument();
  });

  it('shows how far the proof has come, and says so when it is reached or broken', async () => {
    const proof = { measuredAt: '2027-01-20T03:10:00Z', begin: '2026-12-26T00:00:00Z', limit: 20, results: { matches: 61, amount: 1.4, highest: 1.6 }, move: { matches: 44, amount: 12, highest: 23.5, alarm: false } };
    const { unmount } = renderApp('/modell', { '/api/v1/bets': body({ proof }) });
    const move = await screen.findByRole('region', { name: 'Oddsen rör sig åt vårt håll' });
    expect(move).toHaveTextContent(/12,00 kr.*Bevisat.*44 matcher hittills/);
    expect(screen.getByRole('region', { name: 'Resultaten ger oss rätt' })).toHaveTextContent(/1,40 kr.*Inte bevisat än.*61 matcher/);
    expect(screen.getByText(/Det är inte samma sak som vinst.*från 26 december/)).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    unmount();
    renderApp('/modell', { '/api/v1/bets': body({ proof: { ...proof, move: { matches: 60, amount: 0.8, highest: 1.2, alarm: false } } }) });
    expect(await screen.findByRole('alert')).toHaveTextContent('Vänta med att spela');
  });

  it('explains the proof before the first count', async () => {
    renderApp('/modell', { '/api/v1/bets': body({ proof: null }) });
    expect(await screen.findByRole('region', { name: 'Resultaten ger oss rätt' })).toHaveTextContent(/1,00 kr.*Har inte börjat än.*0 matcher/);
  });

  it('labels bets of 218 that stand a quarter of error, and leaves the others alone', async () => {
    const mine: CountBet = { ...open, model: 'average_218', safeEv: 0.021 };
    const { unmount } = renderApp('/spel', { '/api/v1/bets': body({ bets: [mine, { ...mine, id: 'b', matchKey: 'm2', homeTeamName: 'Leeds', safeEv: -0.004 }] }) });
    expect(await screen.findByRole('article', { name: /Arsenal – Chelsea/ })).toHaveTextContent(/Säkrare \+2,1 % om vi bara har rätt till tre fjärdedelar/);
    expect(screen.getByRole('article', { name: /Leeds – Chelsea/ })).toHaveTextContent(/Svagt −0,4 % om/);
    unmount();
    renderApp('/spel', { '/api/v1/bets': body({}) });
    expect(await screen.findByRole('article')).not.toHaveTextContent(/Säkrare|Svagt/);
  });

  it('counts every bet once until all of them are asked for, and can show the safer ones only', async () => {
    const { fetchMock } = renderApp('/spel?visa=rattade&bolag=unibet', { '/api/v1/bets': body({ bets: [won], counts: { pending: 0, settled: 1 } }) });
    expect(await screen.findByText(/räknas en gång, med det första spelet/)).toBeInTheDocument();
    expect(requested(fetchMock)).toContain('/api/v1/bets?model=average_218&status=settled&once=1&limit=50');
    fireEvent.click((await openFilters()).getByRole('button', { name: 'Bara säkrare' }));
    await waitFor(() => expect(requested(fetchMock)).toContain('/api/v1/bets?model=average_218&status=settled&safe=1&once=1&limit=50'));
    fireEvent.click((await openFilters()).getByRole('button', { name: 'Räkna varje gång' }));
    await waitFor(() => expect(requested(fetchMock)).toContain('/api/v1/bets?model=average_218&status=settled&safe=1&limit=50'));
    expect(await screen.findByText(/Här räknas samma match flera gånger/)).toBeInTheDocument();
    // The other model has no label, so the choice goes away and stops working.
    await pickView('Dagens modell');
    await waitFor(() => expect(requested(fetchMock)).toContain('/api/v1/bets?model=count_model_v1&status=settled&limit=50'));
    await openFilters();
    expect(screen.queryByRole('button', { name: 'Bara säkrare' })).not.toBeInTheDocument();
  });

  it('shows the safer ones at both bookmakers, and has no choice of times at bet365', async () => {
    const { fetchMock, unmount } = renderApp('/spel?styrka=sakrare', { '/api/v1/bets': body({}) });
    await waitFor(() => expect(requested(fetchMock)).toEqual(expect.arrayContaining(['/api/v1/bets?model=average_218&status=pending&safe=1&once=1&limit=50', '/api/v1/bets/bet365?status=pending&safe=1&limit=50'])));
    unmount();
    const other = renderApp('/spel?bolag=bet365', { '/api/v1/bets': body({}) });
    fireEvent.click((await openFilters()).getByRole('button', { name: 'Bara säkrare' }));
    await waitFor(() => expect(requested(other.fetchMock)).toContain('/api/v1/bets/bet365?status=pending&safe=1&limit=50'));
    expect(screen.queryByRole('button', { name: 'Räkna en gång' })).not.toBeInTheDocument();
  });

  it('shows how the two kinds of bets have done', async () => {
    renderApp('/modell', { '/api/v1/bets': body({ strength: { safe: { ...summary, bets: 5, settled: 3, expectedEv: 0.09, roi: 0.2, profit: 0.6 }, weak: { ...summary, bets: 4, settled: 2, expectedEv: 0.03, roi: -0.1, profit: -0.2 } } }) });
    expect(await screen.findByRole('row', { name: /Säkrare 5 3 \+9,0 % \+20,0 % \+0,60 u/ })).toBeInTheDocument();
    expect(screen.getByRole('row', { name: /Svagt 4 2 \+3,0 % −10,0 % −0,20 u/ })).toBeInTheDocument();
    expect(screen.getByText(/Säkrare betyder inte säker vinst/)).toBeInTheDocument();
  });

  it('lists every plus line with its result and lets the odds be chosen', async () => {
    const group: PlusGroup = { ...summary, bets: 0, matches: 0, chance: null };
    const line: PlusLine = { ...won, id: 'p1', model: 'average_218', stage: '1d', window: '1d', main: true, span: 'low' };
    const plus: PlusResponse = {
      generatedAt: '2026-12-27T10:00:00Z', main: { ...group, bets: 1, settled: 1, won: 1, matches: 1, chance: 0.68, expectedEv: 0.273, roi: 0.86 }, all: { ...group, bets: 2, settled: 2, won: 1, matches: 1, chance: 0.55, expectedEv: 0.2, roi: -0.07 },
      spans: { low: { ...group, bets: 1 }, middle: group, high: { ...group, bets: 1 } }, counts: { pending: 0, settled: 2 }, hasMore: false,
      lines: [line, { ...line, id: 'p2', line: 14.5, odds: 3.2, main: false, span: 'high', status: 'lost', profit: -1 }],
    };
    const { fetchMock } = renderApp('/spel', { '/api/v1/bets': body({}), '/api/v1/plus': plus });
    await pickView('Alla plus\u2011spel');
    const table = within(await screen.findByRole('table', { name: 'Resultat per odds' }));
    expect(table.getByRole('row', { name: /Alla plus-spel 2 2 1 55 % 50 % \+20,0 % −7,0 %/ })).toBeInTheDocument();
    expect(table.getByRole('row', { name: /Bara huvudspelen 1 1 1 68 % 100 % \+27,3 % \+86,0 %/ })).toBeInTheDocument();
    expect(screen.getByRole('row', { name: /Över 10,5 skott ?Huvudspel.*14 · vinst/ })).toBeInTheDocument();
    expect(screen.getByRole('row', { name: /Över 14,5 skott ?Arsenal.*14 · förlust/ })).toBeInTheDocument();
    // 218 has no corners and there is no other model here.
    const filters = await openFilters();
    expect(filters.queryByRole('button', { name: 'Hörnor' })).not.toBeInTheDocument();
    fireEvent.click(within(filters.getByRole('group', { name: 'Odds' })).getByRole('button', { name: '3–4' }));
    fireEvent.click(within(screen.getByRole('group', { name: 'Kommande eller rättade spel' })).getByRole('button', { name: 'Rättade' }));
    await waitFor(() => expect(requested(fetchMock)).toContain('/api/v1/plus?odds=high&status=settled&limit=200'));
  });
});

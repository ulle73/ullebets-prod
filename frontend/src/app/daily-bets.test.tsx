import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { dailyVerdict, nextDay } from '../components/DailyBets';
import type { DailyBet, DailyResponse } from '../domain/count-bets';
import { openFilters, shownView } from '../test/bet-toolbar';
import { dailyAnswer, dailyBet } from '../test/daily';
import { renderApp } from '../test/render-app';

const HOUR = 3_600_000;
const page = (change: Partial<DailyResponse>, settled = false) => renderApp(`/spel?visa=dagens${settled ? '&klart=ja' : ''}`, { '/api/v1/bets/daily': dailyAnswer(change) });

describe('Dagens spel', () => {
  it('shows where to play, whose number it is and how low the odds can go', async () => {
    page({ bets: [dailyBet({ fairOdds: 1.9512 })] });
    const card = within(await screen.findByRole('article', { name: 'Över 12,5 skott av Arsenal, Arsenal – Chelsea' }));
    for (const text of ['bet365', '2,10', '13,4', '1,96', '+7,6 %']) expect(card.getByText(text)).toBeInTheDocument();
    expect(card.getByRole('link', { name: 'Skott med lagform' })).toHaveAttribute('href', '/spel?visa=skott-lagform');
    expect(card.queryByRole('link', { name: /Unibet/ })).not.toBeInTheDocument();
    expect(shownView()).toBe('Dagens spel');
    expect(screen.getByText(/Att spelen ger vinst är inte bevisat/)).toBeVisible();
    // One list, one result: how much is staked is the only choice.
    expect((await openFilters()).getAllByRole('group').map((group) => group.getAttribute('aria-label'))).toEqual(['Insats på varje spel']);
  });

  it.each([[2.1, /^Oddset var detsamma /], [2.3, /^Oddset var 2,30 .*, vår EV är då \+17,9 %\.$/], [1.9, /^Oddset var 1,90 .*\. Då är spelet inte plus längre\.$/]])('says what the odds were later, %s', async (latest, text) => {
    page({ bets: [dailyBet({ latest: { at: new Date().toISOString(), odds: latest } })] });
    expect(await screen.findByText(text)).toBeInTheDocument();
  });

  it('leads to the match at Unibet, and names the half', async () => {
    page({ bets: [dailyBet({ book: 'unibet', stat: 'cornerKicks', model: 'cornerHalves', scope: 'all', half: 'first', line: 4.5, eventUrl: 'https://www.unibet.se/betting/sports/event/7' })] });
    const card = within(await screen.findByRole('article', { name: /^Över 4,5 hörnor i första halvlek/ }));
    expect(card.getByRole('link', { name: 'Öppna hos Unibet' })).toHaveAttribute('href', 'https://www.unibet.se/betting/sports/event/7');
  });

  it('names the league, and a match in a league followed for corners has no page to open', async () => {
    page({ bets: [dailyBet(), dailyBet({ id: 'c', matchKey: 'sofascore:2', homeTeamName: 'Stockport County', awayTeamName: 'Burton Albion', leagueName: 'League One', cornerLeague: true, stat: 'cornerKicks', model: 'teamCorners', line: 6.5 })] });
    const corner = within(await screen.findByRole('article', { name: 'Över 6,5 hörnor av Stockport County, Stockport County – Burton Albion' }));
    expect(corner.getByText('League One')).toBeInTheDocument();
    expect(corner.getAllByRole('link').map((link) => link.textContent)).toEqual(['Hörnor med lagform']);
    const ordinary = within(screen.getByRole('article', { name: /^Över 12,5 skott/ }));
    expect(ordinary.getByText('Premier League')).toBeInTheDocument();
    expect(ordinary.getByRole('link', { name: 'Arsenal – Chelsea' })).toBeInTheDocument();
  });

  it('shows the corner leagues as a part of the result once they have bets', async () => {
    const some = { ...dailyAnswer().summary, bets: 3, settled: 2, won: 1, profit: 0.2, roi: 0.1 };
    const { unmount } = page({ summary: some, leagues: { ordinary: some, corners: dailyAnswer().summary } }, true);
    expect(await screen.findByRole('table', { name: 'Resultat för varje del av listan' })).not.toHaveTextContent('hörnligorna');
    unmount();
    page({ summary: some, leagues: { ordinary: some, corners: some } }, true);
    expect(await screen.findByRole('table', { name: 'Resultat för varje del av listan' })).toHaveTextContent('I de 11 hörnligorna');
  });

  it('has one result for the whole list', async () => {
    const summary = { ...dailyAnswer().summary, bets: 2, settled: 1, won: 1, profit: 1.1, roi: 1.1, expectedEv: 0.05 };
    page({ summary, worth: { bets: 1, average: 0.03 }, bets: [dailyBet({ status: 'won', profit: 1.1, score: { home: 15, away: 9 }, closingOdds: 1.95, worth: 0.03, latest: null })] }, true);
    const card = await screen.findByRole('article', { name: /^Över 12,5 skott/ });
    expect(card).toHaveTextContent('Skott15–9');
    expect(card).toHaveTextContent('Vinst +1,10 u');
    expect(card).toHaveTextContent('Vi slog sista oddset: 2,10 mot 1,95.');
    expect(card).toHaveTextContent('Enligt bet365:s sista odds, utan avgiften, var spelet värt +3,0 %.');
    expect(screen.getByText(/Listan läses av efter 100 och 300 rättade spel\. Hittills är 1 rättade/)).toBeVisible();
    expect(screen.getByRole('table', { name: 'Resultat för varje del av listan' })).toHaveTextContent('Hos Unibet');
  });

  it('says what the looks gave and when the next one is', () => {
    const said = (verdict: DailyResponse['verdict']) => dailyVerdict(dailyAnswer({ verdict }));
    expect(said({ status: 'promising', bets: 100, next: 300 })).toBe('Efter 100 rättade spel var listan lovande: spelen var värda mer än de kostade. Nästa avläsning kommer efter 300.');
    expect(said({ status: 'drop', bets: 300, next: null })).toBe('Efter 300 rättade spel höll listan inte: spelen var värda mindre än de kostade.');
    expect(said({ status: 'even', bets: 100, next: 300 })).toMatch(/^Efter 100 rättade spel gick det inte att säga/);
  });

  it('takes the first day that has open bets', () => {
    const at = (id: string, hours: number, status: DailyBet['status'] = 'open') => dailyBet({ id, status, startTime: new Date(Date.now() + hours * HOUR).toISOString() });
    expect(nextDay([at('begun', -1, 'waiting'), at('a', 48), at('b', 48.001), at('c', 96)])?.[1].map((bet) => bet.id)).toEqual(['a', 'b']);
    expect(nextDay([])).toBeUndefined();
  });

  it('says plainly when there is nothing, and when it cannot be read', async () => {
    const { unmount } = page({});
    expect(await screen.findByText('Inga spel just nu')).toBeInTheDocument();
    unmount();
    const old = page({}, true);
    expect(await screen.findByText('Listan är ny och har inga rättade spel än')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'rättade spel av modell 218' })).toHaveAttribute('href', '/spel?visa=rattade');
    expect(screen.getByRole('link', { name: 'resultat för alla modeller' })).toHaveAttribute('href', '/spel?visa=topplista');
    old.unmount();
    renderApp('/spel?visa=dagens');
    expect(await screen.findByText('Spelen kunde inte hämtas')).toBeInTheDocument();
  });
});

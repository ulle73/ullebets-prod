import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import type { EarlierMatch, MatchPrices } from '../../domain/prices';
import type { MarketOffer, MatchDetailResponse } from '../../domain/types';
import { BetBuilder } from './BetBuilder';

function offer(changes: Partial<MarketOffer>): MarketOffer {
  const row = { statKey: 'cornerKicks', scope: 'total', period: 'ALL', line: 9.5, overOdds: 2, underOdds: 1.8, valueModel: 'count' as const, expected: 10.4,
    overProbability: 0.55, underProbability: 0.45, overEv: 0.1, underEv: -0.19, eventId: '1', sourceProvider: 'kambi', payloadKind: 'x', updatedAt: '2026-12-25T10:00:00Z', ...changes };
  return { ...row, offerKey: `${row.statKey}|${row.scope}|${row.period}|${row.line}` };
}

const LINK = 'https://www.unibet.se/betting/sports/event/1?coupon=single%7C44%7C%7Cappend%7C';
const game = (id: string, venue: 'home' | 'away', own: number, other: number): EarlierMatch => ({ id, venue, date: '2026-12-01', at: 1_796_000_000 + Number(id), opponent: `Lag ${id}`, counts: { cornerKicks: { ALL: [own, other] } } });
const prices: MatchPrices = {
  matchKey: 'm1', eventUrl: 'https://www.unibet.se/betting/sports/event/1',
  // The two teams met in match 3, which counts once.
  earlier: { home: [game('1', 'home', 9, 2), game('2', 'away', 3, 4), game('3', 'home', 6, 6)], away: [game('3', 'away', 6, 6), game('4', 'away', 1, 5)] },
  lines: { 'cornerKicks|total|ALL|9.5': { history: [['2026-12-24T09:00:00+00:00', 2.2, 1.7], ['2026-12-25T09:00:00+00:00', 2, 1.8]], links: { over: LINK } } },
};

function show(offers: MarketOffer[], changes: Partial<MatchDetailResponse> = {}, startTime = '2099-12-26T20:00:00Z') {
  const data = { match: { matchKey: 'm1', startTime }, marketOffers: offers, actualStats: [], ...changes } as unknown as MatchDetailResponse;
  const client = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity } } });
  client.setQueryData(['match-prices', 'm1'], prices);
  render(<QueryClientProvider client={client}><BetBuilder data={data} homeName="Fulham" awayName="Brighton" /></QueryClientProvider>);
}

describe('bet builder', () => {
  it('shows every line for the chosen team and period', async () => {
    show([offer({}), offer({ line: 10.5 }), offer({ scope: 'home', line: 4.5 }), offer({ scope: 'away', line: 3.5 }), offer({ period: '1ST', line: 4.5 })]);
    expect(screen.getByRole('table', { name: 'Hörnor, Hela matchen, Fulham' })).toBeInTheDocument();
    const team = screen.getByRole('combobox', { name: 'Lag för hörnor' });
    expect(within(team).getAllByRole('option').map((option) => option.textContent)).toEqual(['Fulham', 'Båda lagen', 'Brighton']);
    await userEvent.selectOptions(team, 'Båda lagen');
    const table = screen.getByRole('table', { name: 'Hörnor, Hela matchen, Båda lagen' });
    expect(within(table).getAllByRole('rowheader').map((cell) => cell.textContent)).toEqual(['9,5', '10,5']);
    expect(within(table).getByRole('link', { name: 'Över 9,5 hörnor, Båda lagen, odds 2,00, EV +10,0 %. Öppna hos Unibet' })).toHaveClass('is-plus');
    expect(within(table).getByRole('link', { name: 'Under 9,5 hörnor, Båda lagen, odds 1,80, EV −19,0 %. Öppna hos Unibet' })).toHaveClass('is-minus');
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Period för hörnor' }), 'Första halvlek');
    expect(within(screen.getByRole('table', { name: 'Hörnor, Första halvlek, Båda lagen' })).getAllByRole('rowheader').map((cell) => cell.textContent)).toEqual(['4,5']);
  });

  it('falls back to a team that has lines in the chosen period', async () => {
    show([offer({ scope: 'home', line: 4.5 }), offer({ period: '1ST', line: 4.5 })]);
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Period för hörnor' }), 'Första halvlek');
    expect(screen.getByRole('table', { name: 'Hörnor, Första halvlek, Båda lagen' })).toBeInTheDocument();
  });

  it('goes straight to the line at Unibet, or to the match when the line has no address', () => {
    show([offer({})]);
    const best = within(screen.getByRole('region', { name: 'Bästa spelen' }));
    const over = [best.getByRole('link', { name: /Över 9,5 hörnor/ }), screen.getByRole('link', { name: /Över 9,5 hörnor, Båda lagen/ })];
    for (const link of over) {
      expect(link).toHaveAttribute('href', LINK);
      expect(link).toHaveAttribute('target', '_blank');
    }
    expect(screen.getByRole('link', { name: /Under 9,5/ })).toHaveAttribute('href', 'https://www.unibet.se/betting/sports/event/1');
  });

  it('has no links after kickoff', () => {
    show([offer({})], {}, '2026-01-01T20:00:00Z');
    expect(screen.queryByRole('link')).not.toBeInTheDocument();
  });

  it('shows the moves, chance and fair odds when you point at the odds', async () => {
    show([offer({})]);
    await userEvent.hover(screen.getByRole('link', { name: /Över 9,5 hörnor, Båda lagen/ }));
    const panel = await screen.findByRole('dialog', { name: 'Så har oddset rört sig: Över 9,5 hörnor' });
    for (const text of ['2,20 → 2,00', '55 %', '1,82', '10,4']) expect(panel).toHaveTextContent(text);
  });

  it('counts how often the line was beaten and lists the matches', async () => {
    show([offer({}), offer({ scope: 'home', line: 4.5 })]);
    // Fulham alone: 9, 3 and 6 corners.
    expect(screen.getByRole('button', { name: 'Gick över 4,5 i 2 av 3 matcher. Visa matcherna' })).toHaveTextContent('2/3');
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Lag för hörnor' }), 'Båda lagen');
    // Both teams: 11, 7, 12 and 6 in total.
    const hits = screen.getByRole('button', { name: 'Gick över 9,5 i 2 av 4 matcher. Visa matcherna' });
    await userEvent.hover(hits);
    const panel = within(await screen.findByRole('dialog', { name: /Tidigare matcher/ }));
    expect(panel.getByText('gick över 9,5 (50 %)')).toBeInTheDocument();
    expect(panel.getByRole('row', { name: /Fulham – Lag 1.*11.*över/ })).toBeInTheDocument();
    expect(panel.getByRole('row', { name: /Lag 4 – Brighton.*6.*under/ })).toBeInTheDocument();
    expect(panel.getAllByRole('listitem').map((row) => row.textContent)).toEqual(['Fulham hemma2/2', 'Fulham borta0/1', 'Brighton borta0/1']);
  });

  it('opens on model 218, which only plays over on shots, and keeps the other model to choose', async () => {
    const average = { expected: 9, overProbability: 0.6, underProbability: 0.4, overEv: 0.2, underEv: -0.3 };
    show([offer({ average }), offer({ statKey: 'totalShots', line: 24.5, underOdds: null, overEv: -0.1, average }), offer({ statKey: 'shotsOnGoal', line: 9.5, overEv: 0.3 })]);
    expect(within(screen.getByRole('group', { name: 'Modell' })).getAllByRole('button').map((button) => button.textContent)).toEqual(['Modell 218', 'Dagens modell']);
    expect(screen.getByRole('button', { name: 'Modell 218' })).toHaveAttribute('aria-pressed', 'true');
    expect(within(screen.getByRole('region', { name: 'Bästa spelen' })).getAllByRole('listitem').map((row) => row.textContent)).toEqual([expect.stringContaining('Över 24,5 skott')]);
    expect(screen.getByRole('link', { name: /Över 9,5 skott på mål.*EV saknas/ })).toBeInTheDocument();
    expect(screen.getByText(/räknar inte på alla linor här/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Dagens modell' }));
    expect(screen.getByRole('link', { name: /Över 9,5 skott på mål, Båda lagen.*EV \+30,0 %/ })).toBeInTheDocument();
    expect(screen.queryByText(/Modell 218 räknar inte/)).not.toBeInTheDocument();
  });

  it('opens on the model of today when 218 has never priced the match, and says so', async () => {
    show([offer({})]);
    expect(screen.getByRole('button', { name: 'Dagens modell' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByText('Modell 218 har inte räknat på den här matchen. Därför visas dagens modell.')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Över 9,5 hörnor, Båda lagen.*EV \+10,0 %/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Modell 218' }));
    expect(screen.getByText('Modell 218 har inte räknat på den här matchen.')).toBeInTheDocument();
  });

  it('says that 218 has no values for a half', async () => {
    const average = { expected: 9, overProbability: 0.4, underProbability: 0.6, overEv: -0.2, underEv: 0.1 };
    show([offer({ average }), offer({ period: '1ST', line: 4.5 })]);
    expect(screen.getByText('Modell 218 hittar inget spel med oddsen just nu.')).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Period för hörnor' }), 'Första halvlek');
    expect(screen.getByText('Modell 218 räknar inte på halvlekar. Välj Dagens modell för att se EV.')).toBeInTheDocument();
  });

  it('keeps old formulas out of the list of value and says why', () => {
    show([offer({ statKey: 'yellowCards', line: 3.5, valueModel: 'formula', overEv: 0.3 })]);
    expect(within(screen.getByRole('region', { name: 'Bästa spelen' })).getByText('Ingen lina har +EV med oddsen just nu.')).toBeInTheDocument();
    expect(screen.getByText(/gammal formel som träffat sämre/)).toBeInTheDocument();
  });

  it('shows no value where the old formula only repeats the odds', () => {
    show([offer({ statKey: 'yellowCards', line: 1.5, valueModel: 'formula', overEv: 6.8e-14, underEv: -2e-14 })]);
    expect(screen.getByRole('link', { name: /Över 1,5.*EV saknas/ })).toBeInTheDocument();
    expect(screen.getByText('Vi har ingen egen siffra här, bara Unibets odds.')).toBeInTheDocument();
    expect(screen.queryByText(/gammal formel/)).not.toBeInTheDocument();
  });

  it('hides the under column where none exists and shows odds without a model', () => {
    const unpriced = offer({ statKey: 'totalShots', underOdds: null, overEv: null });
    delete unpriced.valueModel;
    show([unpriced]);
    expect(screen.queryByRole('columnheader', { name: 'Under' })).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: /EV saknas/ })).toBeInTheDocument();
    expect(screen.getByText('Ingen modell har räknat på den här matchen.')).toBeInTheDocument();
  });

  it('sorts value first and shows the result of a played match', () => {
    show([offer({ overEv: 0.02 }), offer({ line: 10.5, overEv: 0.2 })], { actualStats: [{ statKey: 'cornerKicks', period: 'ALL', scope: 'all', actualValue: 11, mappingConfidence: null }] });
    expect(within(screen.getByRole('region', { name: 'Bästa spelen' })).getAllByRole('listitem').map((row) => row.textContent)).toEqual([
      expect.stringContaining('Över 10,5'), expect.stringContaining('Över 9,5')]);
    expect(screen.getByText('Blev 11')).toBeInTheDocument();
  });
});

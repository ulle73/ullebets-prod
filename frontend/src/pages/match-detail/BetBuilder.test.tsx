import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import type { BacktestLine, BacktestPart } from '../../domain/backtest';
import type { EarlierMatch, MatchPrices } from '../../domain/prices';
import type { MatchDetailResponse } from '../../domain/types';
import { BetBuilder } from './BetBuilder';

const LINK = 'https://www.unibet.se/betting/sports/event/1?coupon=single%7C44%7C%7Cappend%7C';
const KEY = 'cornerKicks|total|ALL|9.5';
const both: BacktestLine = { line: 9.5, chance: 0.55, bet365: { over: 1.9, under: 1.9 }, unibet: { over: 2, under: 1.8, offerKey: KEY, eventId: '1' } };
const only = (line: number, over: number | null = 2, under: number | null = 1.8, chance: number | null = 0.4): BacktestLine => ({ line, chance, bet365: { over, under } });
const part = (changes: Partial<BacktestPart> = {}): BacktestPart => ({ statKey: 'cornerKicks', period: 'ALL', scope: 'total', model: 'corners_blend_v1', expected: 10.4, least: 0.02, bet365At: '2026-12-25T09:00:00+00:00', lines: [both], ...changes });
const game = (id: string, venue: 'home' | 'away', own: number, other: number): EarlierMatch => ({ id, venue, date: '2026-12-01', at: 1_796_000_000 + Number(id) * 86_400, opponent: `Lag ${id}`, counts: { cornerKicks: { ALL: [own, other], '1ST': [own - 2, other - 1] } } });
const prices: MatchPrices = {
  matchKey: 'm1', eventUrl: 'https://www.unibet.se/betting/sports/event/1',
  earlier: { home: [game('1', 'home', 9, 2), game('2', 'away', 3, 4), game('3', 'home', 6, 3)], away: [game('4', 'away', 1, 5)] },
  lines: { [KEY]: { history: [['2026-12-24T09:00:00+00:00', 2.2, 1.7], ['2026-12-25T09:00:00+00:00', 2, 1.8]], links: { over: LINK } } },
};

function show(parts: BacktestPart[], changes: Partial<MatchDetailResponse> = {}, startTime = '2099-12-26T20:00:00Z', earlier = prices.earlier) {
  const data = { match: { matchKey: 'm1', startTime }, marketOffers: [{ updatedAt: '2026-12-25T10:00:00Z' }], backtest: { builtAt: null, parts }, actualStats: [], ...changes } as unknown as MatchDetailResponse;
  const client = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity } } });
  client.setQueryData(['match-prices', 'm1'], { ...prices, earlier });
  render(<QueryClientProvider client={client}><BetBuilder data={data} homeName="Fulham" awayName="Brighton" /></QueryClientProvider>);
}
const best = () => within(screen.getByRole('region', { name: 'Bästa spelen' }));
const table = (name: string) => within(screen.getByRole('table', { name }));
const rows = (name: string) => table(name).getAllByRole('rowheader').map((cell) => cell.textContent);

describe('backtest', () => {
  it('has one box for each statistic in the order of bet365 and opens on both teams in the whole match', () => {
    show([part({ statKey: 'yellowCards', model: null, expected: null, least: null }), part({ scope: 'home' }), part(), part({ statKey: 'totalShots', model: 'shots_blend_v1' }), part({ statKey: 'shotsOnGoal', model: 'average_218' })]);
    expect(screen.getAllByRole('heading', { level: 2 }).map((heading) => heading.textContent)).toEqual(['Bästa spelen', 'Skott', 'Skott på mål', 'Hörnor', 'Kort']);
    expect(screen.getByRole('table', { name: 'Hörnor, Hela matchen, Båda lagen' })).toBeInTheDocument();
    for (const name of ['Skott med lagform', 'Modell 218', 'Hörnor med lagform']) expect(screen.getByText(name)).toBeInTheDocument();
  });

  it('shows both bookmakers beside each other with the value in every cell, and frames the one that pays more', () => {
    show([part({ lines: [both, only(10.5)] })]);
    const lines = table('Hörnor, Hela matchen, Båda lagen');
    expect(lines.getAllByRole('columnheader').map((cell) => cell.textContent)).toEqual(['Lina', 'Över', 'Under', 'bet365', 'Unibet', 'bet365', 'Unibet']);
    const first = lines.getByRole('row', { name: /^9,5/ });
    expect(within(first).getAllByRole('cell').map((cell) => cell.textContent)).toEqual(['1,90+4,5 %', '2,00+10,0 %', '1,90−14,5 %', '1,80−19,0 %']);
    expect(within(first).getAllByRole('cell').map((cell) => cell.firstElementChild!.classList.contains('is-best'))).toEqual([false, true, true, false]);
    expect(within(lines.getByRole('row', { name: /^10,5/ })).getAllByRole('cell').map((cell) => cell.textContent)).toEqual(['2,00−20,0 %', '–', '1,80+8,0 %', '–']);
  });

  it('has no column for a side a bookmaker never sells', () => {
    show([part({ lines: [{ ...both, unibet: { over: 2, under: null } }] })]);
    expect(screen.getAllByRole('columnheader').map((cell) => cell.textContent)).toEqual(['Lina', 'Över', 'Under', 'bet365', 'Unibet', 'bet365']);
  });

  it('follows the chosen team and period, and falls back to a team with lines in that period', async () => {
    show([part(), part({ scope: 'home', lines: [only(4.5)] }), part({ scope: 'away', lines: [only(3.5)] }), part({ period: '1ST', model: 'corner_halves_v1', lines: [only(5)] })]);
    const team = screen.getByRole('combobox', { name: 'Lag för hörnor' });
    expect(within(team).getAllByRole('option').map((option) => option.textContent)).toEqual(['Båda lagen', 'Fulham', 'Brighton']);
    await userEvent.selectOptions(team, 'Brighton');
    expect(rows('Hörnor, Hela matchen, Brighton')).toEqual(['3,5']);
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Period för hörnor' }), 'Första halvlek');
    expect(rows('Hörnor, Första halvlek, Båda lagen')).toEqual(['5']);
    expect(screen.getByText('Hörnor per halvlek')).toBeInTheDocument();
  });

  it('shows the lines nearest even odds first and the rest on request', async () => {
    show([part({ lines: [6.5, 7.5, 8.5, 9.5, 10.5, 11.5, 12.5, 13.5].map((line) => only(line, 1 + (line - 5.5) / 4, 1 + 4 / (line - 5.5))) })]);
    expect(rows('Hörnor, Hela matchen, Båda lagen')).toEqual(['7,5', '8,5', '9,5', '10,5', '11,5', '12,5']);
    await userEvent.click(screen.getByRole('button', { name: 'Visa alla 8 linor' }));
    expect(rows('Hörnor, Hela matchen, Båda lagen')).toHaveLength(8);
    expect(screen.getByRole('button', { name: 'Visa färre' })).toHaveAttribute('aria-expanded', 'true');
  });

  it('shows how often exactly that line happened, for the team and period shown', async () => {
    show([part(), part({ scope: 'home', lines: [only(5.5)] }), part({ period: '1ST', lines: [only(6.5)] })]);
    await userEvent.hover(screen.getByRole('button', { name: /^Över 9,5 hörnor, Båda lagen, bet365/ }));
    let panel = within(await screen.findByRole('dialog', { name: 'Tidigare matcher: Över 9,5 hörnor' }));
    // Fulham at home: 11 and 9 in all. Brighton away: 6 in all. Fulham's away match is another kind of match.
    expect(panel.getByText('1 av 3')).toBeInTheDocument();
    expect(panel.getAllByRole('listitem').map((row) => row.textContent)).toEqual(['Fulham hemma, båda lagen1/2', 'Brighton borta, båda lagen0/1']);
    expect(panel.getByRole('row', { name: /Fulham – Lag 1.*11.*träff/ })).toBeInTheDocument();
    expect(panel.getByRole('row', { name: /Lag 4 – Brighton.*6.*miss/ })).toBeInTheDocument();
    for (const text of ['+4,5 %', '55 %', '1,82', '10,4']) expect(panel.getByText(text)).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Lag för hörnor' }), 'Fulham');
    await userEvent.hover(table('Hörnor, Hela matchen, Fulham').getByRole('button', { name: /^Under 5,5/ }));
    panel = within(await screen.findByRole('dialog', { name: 'Tidigare matcher: Under 5,5 hörnor' }));
    // Its own 9 and 6, and the 5 Brighton let Lag 4 have.
    expect(panel.getAllByRole('listitem').map((row) => row.textContent)).toEqual(['Fulham hemma0/2', 'Brighton släpper till borta1/1']);
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Period för hörnor' }), 'Första halvlek');
    await userEvent.hover(table('Hörnor, Första halvlek, Båda lagen').getByRole('button', { name: /^Över 6,5 hörnor, Båda lagen, första halvlek, bet365/ }));
    panel = within(await screen.findByRole('dialog', { name: 'Tidigare matcher: Över 6,5 hörnor' }));
    expect(panel.getByText('1 av 3')).toBeInTheDocument(); // 8, 6 and 3 in the first half
  });

  it('counts only the latest matches when asked to', async () => {
    show([part()], {}, undefined, { home: [1, 2, 3, 4, 5, 6, 7].map((n) => game(String(n), 'home', n < 3 ? 9 : 2, 2)), away: [game('8', 'away', 9, 2)] });
    const over = () => screen.getByRole('button', { name: /^Över 9,5 hörnor, Båda lagen, bet365/ });
    await userEvent.hover(over());
    expect(within(await screen.findByRole('dialog')).getByText('3 av 8')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: '5 senaste' }));
    await userEvent.hover(over());
    expect(within(await screen.findByRole('dialog')).getByText('1 av 6')).toBeInTheDocument(); // the last five at home and the only one away
  });

  it('goes straight to the line at Unibet, or to the match when the line has no address', () => {
    show([part()]);
    for (const link of [best().getByRole('link', { name: /Över 9,5 hörnor/ }), table('Hörnor, Hela matchen, Båda lagen').getByRole('link', { name: /^Över 9,5.*Unibet, odds 2,00, EV \+10,0 %\. Öppna hos Unibet$/ })]) {
      expect(link).toHaveAttribute('href', LINK);
      expect(link).toHaveAttribute('target', '_blank');
    }
    expect(screen.getByRole('link', { name: /^Under 9,5.*Unibet/ })).toHaveAttribute('href', 'https://www.unibet.se/betting/sports/event/1');
  });

  it('has no links after kickoff and shows the result', () => {
    show([part()], { actualStats: [{ statKey: 'cornerKicks', period: 'ALL', scope: 'all', actualValue: 11, mappingConfidence: null }] }, '2026-01-01T20:00:00Z');
    expect(screen.queryByRole('link')).not.toBeInTheDocument();
    expect(screen.getByText('Blev 11')).toBeInTheDocument();
  });

  it('shows how the odds at Unibet have moved', async () => {
    show([part()]);
    await userEvent.hover(table('Hörnor, Hela matchen, Båda lagen').getByRole('link', { name: /^Över 9,5/ }));
    expect(await screen.findByRole('dialog', { name: 'Tidigare matcher: Över 9,5 hörnor' })).toHaveTextContent('2,20 → 2,00');
  });

  it('lists the best bets with the bookmaker that pays most, highest value first', () => {
    show([part({ lines: [{ ...both, chance: 0.52 }] }), part({ scope: 'home', lines: [only(4.5, 2.3, 1.6, 0.5)] }), part({ statKey: 'totalShots', period: '1ST', model: 'shot_halves_v1', least: null, lines: [only(11.5, 3, 1.3, 0.6)] })]);
    expect(best().getAllByRole('listitem').map((row) => row.textContent)).toEqual(['1Över 4,5 hörnorFulham · bet3652,30+15,0 %', '2Över 9,5 hörnorBåda lagen · Unibet2,00+4,0 %']);
  });

  it('shows odds without value where no model of ours has beaten them, and warns where one is untested', () => {
    show([part({ statKey: 'yellowCards', model: null, expected: null, least: null, lines: [only(4.5, 1.9, 1.9, null)] }), part({ statKey: 'totalShots', period: '2ND', model: 'shot_halves_v1', least: null })]);
    expect(screen.getByRole('button', { name: /^Över 4,5 kort.*EV saknas$/ })).toHaveTextContent(/^1,90$/);
    expect(screen.getByText('Vi har ingen modell som slagit oddsen här, så vi visar inget EV.')).toBeInTheDocument();
    expect(screen.getByText(/inte testad mot bolagens odds än/)).toBeInTheDocument();
    expect(best().getByText('Modellerna hittar inget spel med oddsen just nu.')).toBeInTheDocument();
  });

  it('says that 218 is not proven at bet365, and only where bet365 has lines', async () => {
    const shots = part({ statKey: 'shotsOnGoal', model: 'average_218', least: 0 });
    show([shots, { ...shots, scope: 'home', lines: [{ line: 4.5, chance: 0.5, unibet: { over: 2, under: null } }] }]);
    expect(screen.getByText(/inte bevisad mot bet365/)).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Lag för skott på mål' }), 'Fulham');
    expect(screen.queryByText(/inte bevisad mot bet365/)).not.toBeInTheDocument();
  });

  it('says so when there are no odds yet', () => {
    show([], { backtest: null });
    expect(screen.getByText('Inga odds än')).toBeInTheDocument();
  });
});

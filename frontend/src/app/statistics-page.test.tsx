import { DOUBLE_CHANGE, ENDINGS, LEADS, matchesIn, NEXT_GOAL, nextGoalPath, type LeadMinute } from '../domain/leads';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { HabitTeam, Shooter, Trait } from '../domain/habits';
import { MatchHabits } from '../pages/match-detail/MatchHabits';
import { expectedCounts, findings } from '../domain/habits';
import { renderApp } from '../test/render-app';
import { BELIEFS } from '../domain/beliefs';
import { HALF_CARRY } from '../domain/half-carry';
import { ODDS_SIZE } from '../domain/odds-size';
import { ODDS_DRIFT } from '../domain/when-to-bet';

const trait = (value: number, leagueAverage: number, clear: boolean, rank: number): Trait => ({ value, leagueAverage, expected: value, matches: 15, clear, rank, teams: 20 });
const shooter = (name: string, nextShot: number, nextOnTarget: number): Shooter => ({ playerId: name.length, name, position: 'F', matches: 10, shots: 20, onTarget: 8, matchesWithShot: 9, matchesOnTarget: 5, last: [2, 0, 3], lastOnTarget: [1, 0, 1], nextShot, nextOnTarget });
const team = (teamKey: string, teamName: string, shots: number, shooters: Shooter[]): HabitTeam => ({
  teamKey, teamName, leagueKey: 'premier-league', profileDate: '2026-12-25',
  habits: { version: 'habits_v1', matches: 15, traits: { shots: trait(shots, 13, shots > 16, shots > 16 ? 2 : 11), counters: trait(1.1, 1, false, 5) }, form: { totalShots: { matches: 5, average: 14, opponentNormal: 12 } }, shooters },
});
const teams = [team('a', 'Everton', 12, [shooter('Ett', 0.5, 0.4)]), team('b', 'Arsenal', 17, [shooter('Två', 0.8, 0.25)])];
const habits = { leagues: [{ leagueKey: 'premier-league', leagueName: 'Premier League' }], teams };
const schedule = { matches: [{ matchKey: 'sofascore:7', startTime: '2026-12-26T16:00:00Z', leagueKey: 'premier-league', leagueName: 'Premier League', homeTeamKey: 'a', awayTeamKey: 'b', homeTeamName: 'Everton', awayTeamName: 'Arsenal', state: 'scheduled', homeScore: null, awayScore: null, bets: 0 }] };
const responses = { '/api/v1/habits': habits, '/api/v1/schedule': schedule };

describe('statistics page', () => {
  beforeEach(() => { vi.spyOn(Date, 'now').mockReturnValue(Date.parse('2026-12-25T12:00:00Z')); });
  afterEach(() => { vi.restoreAllMocks(); });

  it('sorts the teams by the habit the user picks and marks only what is clear', async () => {
    renderApp('/statistik', responses);
    const names = () => screen.getAllByRole('rowheader').map((cell) => cell.textContent);
    await screen.findByRole('cell', { name: '17,0' });
    expect(names()).toEqual([expect.stringContaining('Arsenal'), expect.stringContaining('Everton')]);
    expect(screen.getByRole('cell', { name: '17,0' })).toHaveClass('is-high');
    expect(screen.getByRole('cell', { name: '12,0' })).not.toHaveClass('is-low');
    fireEvent.click(screen.getByRole('button', { name: 'Skott' }));
    expect(names()[0]).toContain('Everton');
  });

  it('sets the leagues side by side, and says so while the numbers are missing', async () => {
    const numbers = (goals: number, clear: -1 | 0 | 1) => ({ matches: 249, from: '2025-10-18', stats: { goals: { value: goals, clear }, over25: { value: 0.534, clear: 0 } } });
    const leagues = [{ leagueKey: 'premier-league', leagueName: 'Premier League', numbers: numbers(2.88, 0) }, { leagueKey: 'eredivisie', leagueName: 'Eredivisie', numbers: numbers(3.68, 1) }];
    const both = [...teams, { ...teams[0]!, teamKey: 'c', leagueKey: 'eredivisie' }];
    const { unmount } = renderApp('/statistik?visa=ligor', { ...responses, '/api/v1/habits': { leagues, teams: both } });
    expect(await screen.findByRole('cell', { name: '3,68' })).toHaveClass('is-high');
    expect(screen.getByRole('cell', { name: '2,88' })).not.toHaveClass('is-high');
    const compared = within(screen.getAllByRole('table')[0]!);
    expect(compared.getAllByRole('rowheader').map((cell) => cell.textContent)).toEqual([expect.stringContaining('Eredivisie'), expect.stringContaining('249 matcher sedan')]);
    expect(screen.queryByRole('combobox', { name: 'Liga' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Mål' }));
    expect(compared.getAllByRole('rowheader')[0]).toHaveTextContent('Premier League');
    const rare = within(screen.getByRole('region', { name: 'Straff och rött kort i matchen' }));
    expect(rare.getByRole('row', { name: /Ligue 1/ })).toHaveTextContent('Ligue 1199 matcher31 %odds 3,217 %odds 5,7');
    expect(within(screen.getByRole('region', { name: 'Tilläggstid' })).getByRole('row', { name: /Bundesliga/ })).toHaveTextContent('Bundesliga3,6 min5,12,7');
    unmount();
    renderApp('/statistik?visa=ligor', responses);
    expect(await screen.findByText('Siffrorna är inte klara än')).toBeInTheDocument();
  });

  it('switches to fouls, cards and offside', async () => {
    const trapping = { ...teams[1]!, habits: { ...teams[1]!.habits, traits: { ...teams[1]!.habits.traits, offsidesAgainst: trait(3.1, 1.8, true, 1) } } };
    renderApp('/statistik', { ...responses, '/api/v1/habits': { ...habits, teams: [teams[0], trapping] } });
    fireEvent.click(await screen.findByRole('button', { name: 'Fouls, kort och offside' }));
    expect(screen.getByRole('cell', { name: '3,1' })).toHaveClass('is-high');
    expect(screen.queryByRole('columnheader', { name: 'Skott' })).toBeNull();
  });

  it('puts the habit a link asks for first, sorted by it', async () => {
    const changing = teams.map((row, index) => ({ ...row, habits: { ...row.habits, traits: { ...row.habits.traits, newStarters: trait(index ? 1.2 : 4.6, 2.5, true, index ? 20 : 1) } } }));
    renderApp('/statistik?vanor=stil&forst=elvan', { ...responses, '/api/v1/habits': { ...habits, teams: changing } });
    expect((await screen.findAllByRole('columnheader')).map((cell) => cell.textContent)).toEqual(['Lag', 'Nya i elvan', 'Kontringar']);
    expect(screen.getAllByRole('rowheader')[0]).toHaveTextContent('Everton');
  });

  it('says that the style of play rests on old matches, but not the numbers that need no shot data', async () => {
    const mapless = teams.map((row) => ({ ...row, habits: { ...row.habits, shotMaps: { have: 4, of: 10 }, traits: { ...row.habits.traits, xg: trait(1.62, 1.4, false, 4), possession: trait(58, 50, true, 2) } } }));
    renderApp('/statistik', { ...responses, '/api/v1/habits': { ...habits, teams: mapless } });
    expect(await screen.findAllByRole('cell', { name: '1,62' })).toHaveLength(2);
    expect(screen.getAllByRole('cell', { name: '58 %' })).toHaveLength(2);
    expect(screen.queryByText('Skottdata saknas.')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Spelstil' }));
    expect(screen.getByText('Skottdata saknas.').parentElement).toHaveTextContent('bygger därför mest på äldre matcher');
    expect(screen.queryByRole('columnheader', { name: 'xG' })).toBeNull();
  });

  it('ranks the players who often get a card and claims no chance', async () => {
    const booked = (name: string, cards: number, order: number) => ({ playerId: cards, name, position: 'D', matches: 20, cards, last: [...Array<number>(20 - cards).fill(0), ...Array<number>(cards).fill(1)], order });
    const rows = teams.map((row, index) => ({ ...row, habits: { ...row.habits, booked: index ? [booked('Hård', 7, 0.18)] : [booked('Mild', 3, 0.11)] } }));
    renderApp('/statistik', { ...responses, '/api/v1/habits': { ...habits, teams: rows } });
    fireEvent.click(await screen.findByRole('button', { name: 'Kort' }));
    expect(screen.getAllByRole('rowheader').map((cell) => cell.textContent)).toEqual([expect.stringContaining('Hård'), expect.stringContaining('Mild')]);
    expect(screen.getByRole('cell', { name: '7 av 20' })).toBeInTheDocument();
    expect(screen.getByRole('img', { name: 'Kort i 3 av de senaste 10 matcherna' })).toBeInTheDocument();
    expect(screen.queryByText(/chans/i)).toBeNull();
    fireEvent.change(screen.getByRole('searchbox', { name: 'Sök spelare eller lag' }), { target: { value: 'everton' } });
    expect(screen.getAllByRole('rowheader')).toHaveLength(1);
  });

  it('lists the teams whose goals lie far from their chances', async () => {
    const luck = [{ matches: 10, goals: 18, xg: 12.4, against: 9, xgAgainst: 9.6 }, { matches: 10, goals: 8, xg: 12.1, against: 14, xgAgainst: 10.2 }];
    renderApp('/statistik', { ...responses, '/api/v1/habits': { ...habits, teams: teams.map((row, index) => ({ ...row, habits: { ...row.habits, luck: luck[index] } })) } });
    fireEvent.click(await screen.findByRole('button', { name: 'Tur och otur' }));
    expect(within(screen.getByRole('region', { name: 'Fler mål än chanserna' })).getByRole('row', { name: /Everton 18 12,4 \+5,6/ })).toBeInTheDocument();
    expect(within(screen.getByRole('region', { name: 'Färre mål än chanserna' })).getByRole('row', { name: /Arsenal 8 12,1 −4,1/ })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Insläppta mål' }));
    expect(within(screen.getByRole('region', { name: 'Fler insläppta än chanserna' })).getByRole('row', { name: /Arsenal 14 10,2 \+3,8/ })).toBeInTheDocument();
    expect(screen.getByText('Inget lag sticker ut just nu.')).toBeInTheDocument();
  });

  it('shows no list of cards while the profiles lack it', async () => {
    renderApp('/statistik?visa=kort', responses);
    expect(await screen.findByText('Inget att visa just nu')).toBeInTheDocument();
  });

  it('says why the cards are shown, and leaves out league and search', async () => {
    renderApp('/statistik?visa=kort&del=orsaker', responses);
    const why = within((await screen.findByRole('heading', { name: 'Varför spelarna får gula kort' })).closest('section')!);
    expect(why.getByRole('row', { name: /Protester.*17\s%.*\+25\s%.*Som vanligt.*−34\s%/ })).toBeInTheDocument();
    expect(why.getByRole('row', { name: /Maskning.*4\s%.*Nästan inga.*Som vanligt.*\+108\s%/ })).toBeInTheDocument();
    for (const role of ['searchbox', 'combobox']) expect(screen.queryByRole(role)).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Spelare' }));
    expect(await screen.findByRole('searchbox', { name: 'Sök spelare eller lag' })).toBeInTheDocument();
  });

  it('lists the referees under cards, also when no player is listed', async () => {
    const referee = { country: 'England', games: 1092, redPerGame: 0.13, matches: 1 };
    renderApp('/statistik?visa=kort&del=domare', { ...responses, '/api/v1/referees': { referees: [{ ...referee, name: 'Sträng', yellowPerGame: 4.78 }, { ...referee, name: 'Snäll', yellowPerGame: 2.85, redPerGame: null }] } });
    const table = within((await screen.findByRole('heading', { name: 'Domarna som visar flest kort' })).closest('section')!);
    expect(table.getByRole('row', { name: /Sträng.*England.*4,8.*var 8:e match.*1\s?092/ })).toBeInTheDocument();
    expect(table.getByRole('row', { name: /Snäll.*2,9.*—/ })).toBeInTheDocument();
  });

  it('tells only the strongest of the habits that say the same thing', () => {
    const rows = findings('Arsenal', { ...teams[1]!.habits, traits: { shots: trait(17, 13, true, 2), xg: trait(2.1, 1.4, true, 1), corners: trait(7, 5, true, 1) } });
    expect(rows.map((row) => row.key)).toEqual(['xg', 'corners']);
    const styled = { ...teams[1]!.habits, traits: { headerShare: trait(0.3, 0.2, true, 1) } };
    expect(findings('Arsenal', { ...styled, shotMaps: { have: 8, of: 10 } })).toHaveLength(1);
    expect(findings('Arsenal', { ...styled, shotMaps: { have: 7, of: 10 } })).toEqual([]);
  });

  it('hides the choice of habits until there are any to choose', async () => {
    const onlyShots = teams.map((row) => ({ ...row, habits: { ...row.habits, traits: { shots: row.habits.traits.shots } } }));
    renderApp('/statistik', { ...responses, '/api/v1/habits': { ...habits, teams: onlyShots } });
    await screen.findByRole('cell', { name: '17,0' });
    expect(screen.queryByRole('group', { name: 'Vilka vanor' })).toBeNull();
  });

  it('ranks the shooters by chance, for shots and for shots on target, with the next match', async () => {
    renderApp('/statistik?visa=skyttar', responses);
    expect(await screen.findByText('80 %')).toBeInTheDocument();
    const names = () => screen.getAllByRole('rowheader').map((cell) => cell.textContent);
    expect(names()[0]).toContain('Två');
    expect(screen.getByText('1,25')).toBeInTheDocument();
    expect(await screen.findByRole('link', { name: /borta mot Everton/ })).toHaveAttribute('href', '/matcher/match-7');
    fireEvent.click(within(screen.getByRole('group', { name: 'Skott eller skott på mål' })).getByRole('button', { name: 'På mål' }));
    expect(names()[0]).toContain('Ett');
  });

  it('says who often comes on or goes off, and when', async () => {
    const timed = (name: string, cameOn: number[], wentOff: number[]) => ({ ...shooter(name, 0.5, 0.2), last: [2, 0, 3, 1, 0], cameOn, wentOff, changesKnown: 5 });
    const rows = [timed('Inhoppare', [63, 0, 70, 80, 75], [0, 0, 0, 0, 0]), timed('Utbytt', [0, 0, 0, 0, 0], [60, 61, 62, 63, 64]), timed('Sent', [0, 0, 0, 0, 0], [88, 89, 90, 86, 87])];
    renderApp('/statistik?visa=skyttar', { ...responses, '/api/v1/habits': { ...habits, teams: [{ ...teams[0]!, habits: { ...teams[0]!.habits, shooters: rows } }] } });
    const on = await screen.findByRole('row', { name: /Inhoppare.*inhoppare i 4 av 5/ });
    expect(within(on).getByRole('img', { name: /2, kom in i minut 63; 0; 3, kom in i minut 70/ })).toBeInTheDocument();
    expect(screen.getByText('utbytt i 5 av 5')).toBeInTheDocument();
    expect(screen.getByText(/En prick under stapeln/)).toBeInTheDocument();
    // A change in the last minutes costs few shots.
    expect(screen.getByRole('row', { name: /Sent/ })).not.toHaveTextContent('utbytt');
  });

  it('gives no chance, and says why, when the last matches lack shot data', async () => {
    const stale = { ...teams[1]!, habits: { ...teams[1]!.habits, shotMaps: { have: 4, of: 10 }, shooters: [{ ...shooter('Två', 0.8, 0.25), nextShot: null, nextOnTarget: null }] } };
    renderApp('/statistik?visa=skyttar', { ...responses, '/api/v1/habits': { ...habits, teams: [teams[0], stale] } });
    expect((await screen.findByText('Skottdata saknas.')).parentElement).toHaveTextContent('Arsenal: 6 av de senaste 10 matcherna. Deras siffror kommer från äldre matcher, så för dem visar vi ingen chans.');
    expect(screen.getByText('50 %')).toBeInTheDocument();
    expect(screen.queryByText(/En prick under stapeln/)).toBeNull();
    expect(screen.queryByText('80 %')).toBeNull();
    expect(screen.getAllByRole('rowheader')[0]).toHaveTextContent('Ett');
  });

  it('counts how often a shooter cleared a higher line, without a chance we have not tested', async () => {
    renderApp('/statistik?visa=skyttar&lina=1.5', responses);
    expect(await screen.findByRole('columnheader', { name: 'Över 1,5' })).toBeInTheDocument();
    expect(screen.queryByRole('columnheader', { name: 'Chans nästa match' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Över 0,5' }));
    expect(screen.getByRole('columnheader', { name: 'Chans nästa match' })).toBeInTheDocument();
  });

  it('says so when the numbers are not calculated yet', async () => {
    renderApp('/statistik', { ...responses, '/api/v1/habits': { leagues: [], teams: [] } });
    expect(await screen.findByText('Siffrorna är inte klara än')).toBeInTheDocument();
  });

  it('expects each team to do its own count plus what the opponent draws', () => {
    const pair = (own: number, drawn: number) => ({ ...teams[0]!.habits, nextCounts: { offsides: { home: 2, away: 1.5, own, drawn } } });
    const [row] = expectedCounts(pair(0.5, 1), pair(-0.25, 0.25));
    expect(row).toEqual({ stat: 'offsides', home: 2.75, away: 2.25, league: { home: 2, away: 1.5 } });
    expect(expectedCounts(teams[0]!.habits, pair(0, 0))).toEqual([]);
  });

  it('drops the forecast once the match is played', () => {
    const block = { ...teams[0]!.habits, nextCounts: { offsides: { home: 2, away: 1.5, own: 0, drawn: 0 } } };
    const sides = [{ tone: 'home' as const, name: 'Hemma', habits: block }, { tone: 'away' as const, name: 'Borta', habits: block }];
    const { rerender } = render(<MemoryRouter><MatchHabits sides={sides} /></MemoryRouter>);
    expect(screen.getByRole('region', { name: 'Väntat i matchen' })).toBeInTheDocument();
    rerender(<MemoryRouter><MatchHabits sides={sides} played /></MemoryRouter>);
    expect(screen.queryByRole('region', { name: 'Väntat i matchen' })).not.toBeInTheDocument();
  });

  it('lists the coming matches furthest above the league first', async () => {
    const counts = (drawn: number) => ({ offsides: { home: 2, away: 1.5, own: 0, drawn } });
    const ready = teams.map((row, index) => ({ ...row, habits: { ...row.habits, nextCounts: counts(index === 0 ? 1.5 : 0) } }));
    renderApp('/statistik?visa=matcher', { ...responses, '/api/v1/habits': { ...habits, teams: ready } });
    const first = await screen.findByRole('link', { name: /^Arsenal.*borta mot Everton/ });
    expect(first).toHaveAttribute('href', '/matcher/match-7');
    expect(screen.getAllByRole('rowheader')[0]).toContainElement(first);
    expect(screen.getByText('3,0')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Fouls' }));
    expect(screen.getByText('Inget att visa just nu')).toBeInTheDocument();
  });

  it('shows what Unibet keeps on each bet, cheapest first and without a league to pick', async () => {
    renderApp('/statistik?visa=avgift', responses);
    const [fees] = await screen.findAllByRole('table');
    const rows = within(fees!).getAllByRole('rowheader');
    expect(rows[0]).toHaveTextContent('1X2');
    expect(rows.at(-1)).toHaveTextContent('Flest skott på mål');
    const kept = within(fees!).getAllByRole('cell').map((cell) => Number.parseFloat(cell.textContent.replace(',', '.')));
    expect(kept).toEqual([...kept].sort((a, b) => a - b));
    expect(screen.queryByRole('combobox', { name: 'Liga' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Vanor' }));
    expect(await screen.findByRole('cell', { name: '17,0' })).toBeInTheDocument();
  });

  it('shows that long odds give less back than short ones', async () => {
    renderApp('/statistik?visa=avgift', responses);
    const part = await screen.findByRole('region', { name: 'Låga eller höga odds?' });
    expect(within(part).getByRole('row', { name: /5 och uppåt.*11 av 100 gick in.*24,4 kr/ })).toBeInTheDocument();
    fireEvent.click(within(part).getByRole('button', { name: 'Hörnor' }));
    expect(within(part).getByRole('row', { name: /5 och uppåt.*31,0 kr/ })).toBeInTheDocument();
    for (const rows of Object.values(ODDS_SIZE)) expect(rows.map((row) => row.back)).toEqual(rows.map((row) => row.back).sort((a, b) => b - a));
  });

  it('shows which way the odds go before kickoff, in shares that add up', async () => {
    renderApp('/statistik?visa=tidigt', responses);
    const falling = (await screen.findByRole('heading', { name: 'Oddset brukar sjunka' })).closest('section')!;
    expect(within(falling).getByText('Över skott på mål').closest('li')).toHaveTextContent('−2,3 % i snitt364321');
    expect(within(falling).queryByText('Över hörnor')).toBeNull();
    expect(screen.getByRole('button', { name: 'Spela tidigt?' })).toHaveAttribute('aria-pressed', 'true');
    expect(ODDS_DRIFT.every((row) => row.down + row.up < 100 && (row.way === 'none' || (row.way === 'down') === row.change < 0))).toBe(true);
    expect(screen.queryByRole('combobox', { name: 'Liga' })).toBeNull();
  });

  it('says that a spell of shots does not lead to a goal, without a minute to choose', async () => {
    renderApp('/statistik?visa=ledningar&fraga=tryck', responses);
    expect(await screen.findByText('Tryck ger inte fler mål.')).toBeInTheDocument();
    const row = screen.getByRole('rowheader', { name: /3 skott eller fler/ }).closest('tr')!;
    expect(row).toHaveTextContent('17,0 %väntat 17,3 %');
    expect(row).toHaveTextContent('1,78väntat 1,60');
    expect(screen.queryByRole('button', { name: 'Halvtid' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Kvar av matchen' }));
    expect(await screen.findByRole('button', { name: 'Halvtid' })).toBeInTheDocument();
  });

  it('shows that a double change gives more shots but no more goals', async () => {
    renderApp('/statistik?visa=ledningar&fraga=byte', responses);
    expect(await screen.findByText('Efter ett dubbelbyte blir det fler skott, men inte fler mål.')).toBeInTheDocument();
    expect(screen.getByRole('rowheader', { name: 'Egna skott' }).closest('tr')).toHaveTextContent('Egna skott2,11väntat 2,472,41väntat 2,23');
    expect(screen.queryByRole('button', { name: 'Halvtid' })).toBeNull();
    const [own, against] = DOUBLE_CHANGE.map((row) => row.after / row.afterExpected);
    expect([Math.round(100 * own!), Math.round(100 * against!)]).toEqual([108, 93]);
  });

  it('says that an unusual first half is not repeated, and has it both ways', async () => {
    renderApp('/statistik?visa=ledningar&fraga=halvtid', responses);
    expect(await screen.findByText('Räkna inte med en repris.')).toBeInTheDocument();
    const row = (name: string) => screen.getByRole('rowheader', { name }).closest('tr');
    expect(row('Hörnor')).toHaveTextContent('Hörnor8,3normalt 4,75,5normalt 5,40,6kan vara slump');
    expect(row('Gula kort')).toHaveTextContent('2,6normalt 2,7Inga');
    fireEvent.click(screen.getByRole('button', { name: 'Ovanligt få' }));
    expect(row('Hörnor')).toHaveTextContent('Hörnor1,7normalt 4,75,1normalt 5,4');
    expect(screen.queryByRole('button', { name: 'Halvtid' })).toBeNull();
    // No half repeats itself: what follows is always the smaller part.
    for (const { ofTen, most, fewest } of HALF_CARRY) {
      expect(ofTen).toBeLessThan(2);
      expect(Math.abs(most.second - most.secondNormal)).toBeLessThan((most.first - most.firstNormal) / 3);
      expect(Math.abs(fewest.second - fewest.secondNormal)).toBeLessThan((fewest.firstNormal - fewest.first) / 3);
    }
    fireEvent.click(screen.getByRole('button', { name: 'Efter tryck' }));
    expect(await screen.findByText('Tryck ger inte fler mål.')).toBeInTheDocument();
  });

  it('shows which bets go in together and the fair odds for both', async () => {
    renderApp('/statistik?visa=kombinera', responses);
    const together = within(await screen.findByRole('region', { name: 'Hör ihop' }));
    const row = together.getByRole('rowheader', { name: 'Lagets skott och lagets hörnor' }).closest('tr')!;
    expect(row).toHaveTextContent('62 %30 %2,90');
    const odds = (name: string) => within(screen.getByRole('region', { name })).getAllByRole('row').slice(1).map((line) => Number.parseFloat(line.lastElementChild!.textContent.replace(',', '.')));
    expect(Math.max(...odds('Hör ihop'))).toBeLessThan(4);
    expect(Math.min(...odds('Motarbetar varandra'))).toBeGreaterThan(4);
    expect(new Set(odds('Har inget med varandra att göra'))).toEqual(new Set([4]));
    expect(screen.queryByRole('combobox', { name: 'Liga' })).toBeNull();
  });

  it('shows how matches end from a lead and leaves out scores with too few matches', async () => {
    renderApp('/statistik?visa=ledningar', responses);
    const endings = async () => within(await screen.findByRole('list', { name: 'Så slutar matcherna' })).getAllByRole('listitem');
    expect((await endings())[1]).toHaveTextContent('Hemmalaget leder med ett360 matcherHemmaseger75 %Oavgjort15 %Bortaseger10 %');
    fireEvent.click(screen.getByRole('button', { name: '15 min' }));
    expect(await endings()).toHaveLength(3);
    expect(screen.getByText(/för få matcher: hemmalaget leder med två eller fler, bortalaget leder med två eller fler/)).toBeInTheDocument();
  });

  it('shows who scores the next goal from the same matches as the endings', async () => {
    for (const minute of Object.keys(ENDINGS) as LeadMinute[]) for (const lead of LEADS) expect(matchesIn(NEXT_GOAL[minute][lead])).toBe(matchesIn(ENDINGS[minute][lead]));
    renderApp('/statistik?visa=ledningar', responses);
    fireEvent.click(await screen.findByRole('button', { name: 'Nästa mål' }));
    const rows = () => within(screen.getByRole('list', { name: 'Vem som gör nästa mål' })).getAllByRole('listitem');
    expect(rows()[2]).toHaveTextContent('Lika594 matcherHemmalaget43 %Inget mer mål20 %Bortalaget37 %');
    fireEvent.click(screen.getByRole('button', { name: '75 min' }));
    expect(rows()[2]).toHaveTextContent('Lika406 matcherHemmalaget26 %Inget mer mål50 %Bortalaget24 %');
  });

  it('shows what is left of a match, with corners only at half time', async () => {
    renderApp('/statistik?visa=ledningar&fraga=kvar', responses);
    const rows = async () => within(await screen.findByRole('list', { name: 'Så mycket är kvar' })).getAllByRole('listitem').map((row) => row.textContent);
    expect(await rows()).toEqual(['Mål1,6 kvar av 2,956 %', 'Skott15,1 kvar av 27,755 %', 'Skott på mål5,1 kvar av 9,355 %', 'Gula kort2,7 kvar av 4,067 %', 'Hörnor5,4 kvar av 10,054 %', 'Frisparkar12,4 kvar av 23,653 %', 'Inkast18,6 kvar av 37,450 %']);
    fireEvent.click(screen.getByRole('button', { name: '75 min' }));
    expect(await rows()).toHaveLength(4);
    expect(screen.getByText(/visas vid halvtid/)).toBeInTheDocument();
  });

  it('opens the next goal at the minute the match page asks for', async () => {
    expect([0, 20, 40, 55, 85].map(nextGoalPath).map((path) => path.split('minut=')[1])).toEqual(['15', '15', '45', '60', '75']);
    renderApp(nextGoalPath(75), responses);
    expect(await screen.findByRole('button', { name: '75 min' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: 'Nästa mål' })).toHaveAttribute('aria-pressed', 'true');
  });

  it('answers common beliefs with a verdict, a number and what it rests on', async () => {
    renderApp('/statistik?visa=myter', responses);
    const belief = (await screen.findByRole('heading', { name: 'Lag i underläge skjuter mer' })).closest('li')!;
    expect(belief).toHaveTextContent('+14 %');
    expect(belief).toHaveTextContent('Stämmer');
    expect(screen.getByRole('heading', { name: 'Ett skott i underläge är lika farligt som andra skott' }).closest('li')).toHaveTextContent('Stämmer inte−10 %');
    expect(screen.queryByRole('heading', { name: '2–0 är den farligaste ledningen' })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: `Visa alla ${BELIEFS.length}` }));
    expect(screen.getByRole('heading', { name: '2–0 är den farligaste ledningen' }).closest('li')).toHaveTextContent('Stämmer inte');
    expect(screen.queryByRole('button', { name: /^Visa alla/ })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Lag och form' }));
    expect(screen.queryByRole('heading', { name: '2–0 är den farligaste ledningen' })).not.toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Laget slår tillbaka efter en storförlust' }).closest('li')).toHaveTextContent('Går inte att säga32 %');
    expect(screen.queryByRole('combobox', { name: 'Liga' })).toBeNull();
    expect(screen.getByRole('link', { name: 'Se lagen just nu' })).toHaveAttribute('href', '/statistik?visa=tur');
  });

  it('offers fouls and tackles only once they have been fetched', async () => {
    const { unmount } = renderApp('/statistik?visa=kort', responses);
    await screen.findByRole('button', { name: 'Kort' });
    expect(screen.queryByRole('button', { name: 'Fouls, tacklingar, assist' })).toBeNull();
    unmount();
    const counts = (name: string, foul: number) => ({ playerId: foul, name, position: 'M', matches: 5, minutes: [90, 90, 90, 90, 90], fouls: Array<number>(5).fill(foul), fouled: Array<number>(5).fill(0), tackles: Array<number>(5).fill(3 - foul) });
    const rows = teams.map((row, index) => ({ ...row, habits: { ...row.habits, players: [index ? counts('Hård', 2) : counts('Mild', 1)] } }));
    renderApp('/statistik', { ...responses, '/api/v1/habits': { ...habits, teams: rows } });
    fireEvent.click(await screen.findByRole('button', { name: 'Fouls, tacklingar, assist' }));
    const first = () => screen.getAllByRole('rowheader')[0]!.textContent;
    expect(first()).toContain('Hård');
    fireEvent.click(screen.getByRole('button', { name: 'Tacklingar' }));
    expect(first()).toContain('Mild');
    fireEvent.change(screen.getByRole('searchbox', { name: 'Sök spelare eller lag' }), { target: { value: 'hård' } });
    expect(screen.getAllByRole('rowheader')).toHaveLength(1);
  });

  it('puts the highest chance against the next opponent first, and only when that match is near', async () => {
    const player = (name: string, id: number) => ({ playerId: id, name, position: 'M', matches: 5, minutes: [90, 90, 90, 90, 90], fouls: [2, 1, 2, 1, 2], fouled: [1, 1, 1, 1, 1], tackles: [1, 1, 1, 1, 1] });
    // Everton is fouled far more than Arsenal, so the player who meets Everton comes first.
    const rows = teams.map((row, index) => ({ ...row, habits: { ...row.habits, nextCounts: { fouls: { home: 11, away: 11, own: 0, drawn: index ? -2 : 3 } }, players: [player(index ? 'Möter Everton' : 'Möter Arsenal', index + 1)] } }));
    const served = { ...responses, '/api/v1/habits': { ...habits, teams: rows } };
    const { unmount } = renderApp('/statistik?visa=fouls', served);
    expect(await screen.findByRole('columnheader', { name: 'Chans nu' })).toBeInTheDocument();
    expect(screen.getAllByRole('rowheader').map((cell) => cell.textContent)).toEqual([expect.stringContaining('Möter Everton'), expect.stringContaining('Möter Arsenal')]);
    expect(screen.getByText(/gjorde 45 % minst två fouls/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Över 0,5' }));
    expect(screen.queryByRole('columnheader', { name: 'Chans nu' })).toBeNull();
    unmount();
    renderApp('/statistik?visa=fouls', { ...served, '/api/v1/schedule': { matches: schedule.matches.map((match) => ({ ...match, startTime: '2027-01-10T16:00:00Z' })) } });
    await screen.findByRole('columnheader', { name: 'Över 1,5' });
    expect(screen.queryByRole('columnheader', { name: 'Chans nu' })).toBeNull();
  });

  it('folds the menu into one row on a phone once something is chosen', async () => {
    vi.stubGlobal('matchMedia', () => ({ matches: true, addEventListener: () => undefined, removeEventListener: () => undefined }));
    try {
      renderApp('/statistik', responses);
      fireEvent.click(await screen.findByRole('button', { name: 'Kort' }));
      const row = screen.getByRole('button', { name: /Spelare\s*Kort\s*Byt statistik/ });
      expect(row).toHaveFocus();
      expect(row).toHaveAttribute('aria-expanded', 'false');
      expect(screen.queryByRole('button', { name: 'Skyttar' })).toBeNull();
      fireEvent.click(row);
      fireEvent.click(screen.getByRole('button', { name: 'Unibets avgift' }));
      expect(screen.getByRole('button', { name: /Spel\s*Unibets avgift/ })).toHaveFocus();
      expect(screen.queryByRole('button', { name: 'Skyttar' })).toBeNull();
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it('only calls out habits that are clearly different from the league', () => {
    expect(findings('Arsenal', teams[1]!.habits)).toEqual([expect.objectContaining({ key: 'shots', phrase: 'skjuter mycket', value: '17,0', league: '13,0', rank: '2:a mest i ligan' })]);
    expect(findings('Everton', teams[0]!.habits)).toEqual([]);
    // Two teams share the last place: both have the least.
    const low = { ...trait(9, 13, true, 19), teams: 20, rankLow: 1 };
    expect(findings('Everton', { ...teams[0]!.habits, traits: { shots: low } })[0]!.rank).toBe('minst i ligan');
    expect(findings('Everton', null)).toEqual([]);
  });
});

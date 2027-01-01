import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { goalPick, type CountSummary, type GoalBet, type GoalBetsResponse } from '../domain/count-bets';
import { openFilters, shownView } from '../test/bet-toolbar';
import { renderApp } from '../test/render-app';

const none: CountSummary = { closed: 0, beatClose: 0, closeGain: null, bets: 0, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const bet: GoalBet = {
  id: 'goals_v1:m1', matchKey: 'm1', homeTeamKey: null, awayTeamKey: null, homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: '2026-12-30T20:00:00Z',
  stat: 'goals', stage: '2h', window: '2h', scope: 'all', side: 'over', line: 2.75, odds: 2.1, probability: 0.5, ev: 0.05, placedAt: '2026-12-30T19:00:00Z', minutesBefore: 60,
  status: 'open', profit: null, actual: null, closingOdds: null, book: 'bet365', against: 'pinnacle', fairOdds: 2, otherOdds: 1.95, score: null, worth: null, cornerLeague: false,
};
const data = (more: Partial<GoalBetsResponse> = {}): GoalBetsResponse => ({
  generatedAt: '2026-12-30T19:05:00Z', needed: 300, judged: 61, summary: { ...none, bets: 1 }, returned: 0, worth: { bets: 0, average: null },
  markets: { total: { ...none, bets: 1 }, team: none, handicap: none, result: none }, curve: [], counts: { pending: 1, settled: 0 }, bets: [bet], hasMore: false, ...more,
});

describe('bets on goals at bet365', () => {
  it('says every kind of bet in words', () => {
    expect(goalPick(bet)).toBe('Över 2,75 mål');
    expect(goalPick({ ...bet, scope: 'away', side: 'under', line: 1.5 })).toBe('Under 1,5 mål av Chelsea');
    expect(goalPick({ ...bet, scope: 'handicap', side: 'home', line: -0.5 })).toBe('Arsenal −0,5');
    expect(goalPick({ ...bet, scope: 'handicap', side: 'away', line: -0.5 })).toBe('Chelsea +0,5');
    expect(goalPick({ ...bet, scope: 'handicap', side: 'away', line: 0 })).toBe('Chelsea 0');
    expect(goalPick({ ...bet, scope: 'result', side: 'home', line: 0 })).toBe('Arsenal vinner');
    expect(goalPick({ ...bet, scope: 'result', side: 'draw', line: 0 })).toBe('Oavgjort');
  });

  it('shows the bet, what Pinnacle thinks and that the test pointed to no', async () => {
    renderApp('/spel?visa=mal', { '/api/v1/bets/goals': data() });
    const row = await screen.findByRole('article', { name: 'Över 2,75 mål' });
    expect(row).toHaveTextContent('Pappersspel hos bet365');
    expect(row).toHaveTextContent('Rätt odds enligt Pinnacle2,00');
    expect(row).toHaveTextContent('Halva insatsen ligger på gränsen under och halva på gränsen över.');
    expect(screen.getByText(/0 av 300 spel rättade\. Modellen är inte bevisad.*61 matcher är jämförda/)).toBeInTheDocument();
    expect(screen.getByText(/pekade mot nej/)).toBeInTheDocument();
    // One list, one result: how much is staked is the only choice.
    expect((await openFilters()).getAllByRole('group').map((group) => group.getAttribute('aria-label'))).toEqual(['Insats på varje spel']);
  });

  it('shows the Asian corners the same way', async () => {
    const corner: GoalBet = { ...bet, stat: 'cornerKicks', scope: 'half', side: 'under', line: 4.5, status: 'won', profit: 1.1, score: { home: 1, away: 3 } };
    expect(goalPick({ ...corner, scope: 'handicap', side: 'away', line: 1.5 })).toBe('Chelsea −1,5 hörnor');
    renderApp('/spel?visa=asiatiska&klart=ja', { '/api/v1/bets/asian-corners': data({ markets: { total: none, half: { ...none, bets: 1 }, handicap: none }, bets: [corner] }) });
    const row = await screen.findByRole('article', { name: 'Under 4,5 hörnor i första halvlek' });
    expect(row).toHaveTextContent('Vinst +1,10 u');
    expect(row).toHaveTextContent('Hörnor1–3');
    const table = screen.getByRole('table', { name: 'Resultat för varje typ av hörnspel' });
    expect(table).toHaveTextContent('Första halvlek');
    expect(table).not.toHaveTextContent('Ett lags mål');
    expect(screen.getByText(/pekade mot ja, men på bara 18 spel/)).toBeInTheDocument();
  });

  it('shows every corner line the same way', async () => {
    const corner: GoalBet = { ...bet, stat: 'cornerKicks', scope: 'home', side: 'over', line: 5.5 };
    renderApp('/spel?visa=hornlinor', { '/api/v1/bets/corner-lines': data({ markets: { total: none, team: { ...none, bets: 1 } }, bets: [corner] }) });
    expect(await screen.findByRole('article', { name: 'Över 5,5 hörnor av Arsenal' })).toHaveTextContent('Ett lag');
    expect(screen.getByRole('heading', { name: 'Alla hörnlinor' })).toBeInTheDocument();
    expect(screen.getByRole('table', { name: 'Resultat för varje typ av hörnspel' })).toHaveTextContent('Ett lags hörnor');
    expect(screen.getByText(/felmarginalen var lika stor/)).toBeInTheDocument();
  });

  it('shows the stake of the model that adjusts itself, and what it has learned', async () => {
    const corner: GoalBet = { ...bet, stat: 'cornerKicks', scope: 'all', side: 'under', line: 9.5, status: 'won', stake: 0.5, profit: 0.55, flat: 1.1, pinnacleOdds: 1.95, score: { home: 4, away: 3 } };
    renderApp('/spel?visa=sjalvjusterande&klart=ja', { '/api/v1/bets/adaptive': data({ markets: { total: { ...none, bets: 1 }, team: none }, bets: [corner], learned: { pinnacle: 0.911, level: 0, matches: 2536, new: 1 } }) });
    const row = await screen.findByRole('article', { name: 'Under 9,5 hörnor' });
    expect(row).toHaveTextContent('Vinst +0,55 u');
    expect(row).toHaveTextContent('Rätt odds enligt modellen2,00');
    expect(row).toHaveTextContent('Insats0,50 u');
    expect(screen.getByRole('heading', { name: 'Självjusterande' })).toBeInTheDocument();
    expect(screen.getByText(/litar den till 91 % på Pinnacle och 9 % på bet365.*2\s536 matcher, 1 av dem är ny/)).toBeInTheDocument();
    expect(screen.getByText(/lika bra som ”Alla hörnlinor”, inte bättre/)).toBeInTheDocument();
    expect(screen.queryByText(/spelar 1 enhet på papper/)).not.toBeInTheDocument();
  });

  it('shows the goals with fresh odds, and how far it is to the first answer', async () => {
    renderApp('/spel?visa=farska-mal', { '/api/v1/bets/fresh-goals': data({ markets: { total: { ...none, bets: 1 } }, bets: [{ ...bet, line: 2.5 }], worth: { bets: 12, average: 0.03 }, firstRead: 50 }) });
    expect(await screen.findByRole('article', { name: 'Över 2,5 mål' })).toHaveTextContent('Pappersspel hos bet365');
    expect(screen.getByRole('heading', { name: 'Mål med färska odds' })).toBeInTheDocument();
    expect(screen.getByText(/när 50 spel har fått Pinnacles sista odds\. Hittills har 12 det\./)).toBeInTheDocument();
    expect(screen.getByRole('table', { name: 'Resultat för målspelen' })).not.toHaveTextContent('Ett lags mål');
    expect(screen.getByText(/att spelen ger vinst är inte bevisat/)).toBeInTheDocument();
  });

  it('shows several corner bets on the same match under one heading', async () => {
    const corner = (scope: 'all' | 'home', line: number): GoalBet => ({ ...bet, id: `fresh_corners_v1:m1:${scope}`, stat: 'cornerKicks', scope, line });
    renderApp('/spel?visa=flera-hornspel', { '/api/v1/bets/fresh-corners': data({ summary: { ...none, bets: 2 }, markets: { total: { ...none, bets: 1 }, team: { ...none, bets: 1 } }, counts: { pending: 2, settled: 0 }, bets: [corner('all', 9.5), corner('home', 4.5)] }) });
    expect(await screen.findByRole('article', { name: 'Över 9,5 hörnor' })).toBeInTheDocument();
    const bets = screen.getAllByRole('article', { name: /hörnor/ });
    expect(bets).toHaveLength(2);
    expect(bets[1]).toHaveTextContent('Arsenal');
    expect(screen.getByRole('heading', { name: 'Flera hörnspel' })).toBeInTheDocument();
    expect(shownView()).toBe('Flera hörnspel');
    expect(screen.getByText(/högst tre per match/)).toBeInTheDocument();
    expect(screen.queryByText(/högst ett spel per match/)).not.toBeInTheDocument();
    expect(screen.getByRole('table', { name: 'Resultat för varje typ av hörnspel' })).toHaveTextContent('Ett lags hörnor');
  });

  it('shows what Pinnacle and the form of the teams say about the corners', async () => {
    const corner: GoalBet = { ...bet, id: 'corners_blend_v1:m1:home', stat: 'cornerKicks', scope: 'home', line: 5.5, otherOdds: null, corners: { pinnacle: 5.04, ours: 6.2, both: 5.71 } };
    renderApp('/spel?visa=hornor-lagform', { '/api/v1/bets/team-corners': data({ markets: { total: none, team: { ...none, bets: 1 } }, bets: [corner, { ...corner, id: 'corners_blend_v1:m1:all', scope: 'all', line: 9.5, corners: { pinnacle: 9.8, ours: null, both: 9.7 } }] }) });
    const row = await screen.findByRole('article', { name: 'Över 5,5 hörnor av Arsenal' });
    expect(row).toHaveTextContent('Pinnacles odds säger 5,0 hörnor och lagens form 6,2. Modellen räknar med 5,7.');
    expect(row).toHaveTextContent('Rätt odds enligt modellen');
    expect(screen.getByRole('article', { name: 'Över 9,5 hörnor' })).toHaveTextContent('Ett av lagen spelar en match till innan');
    expect(screen.getByRole('heading', { name: 'Hörnor med lagform' })).toBeInTheDocument();
    expect(shownView()).toBe('Hörnor med lagform');
    expect(screen.getByText(/Att spelen ger vinst är inte bevisat/)).toBeInTheDocument();
  });

  it('shows corners in each half, whose they are and what the model expects there', async () => {
    const corner: GoalBet = { ...bet, id: 'corner_halves_v1:m1:second_home', stat: 'cornerKicks', scope: 'home', half: 'second', line: 2.5, otherOdds: null, status: 'won', profit: 1.1, score: { home: 4, away: 1 }, corners: { pinnacle: 5.04, ours: 6.2, both: 5.71, half: 3.03 } };
    const first: GoalBet = { ...corner, id: 'corner_halves_v1:m1:first_all', scope: 'all', half: 'first', line: 4.5, status: 'lost', profit: -1, score: { home: 1, away: 1 }, corners: { pinnacle: 9.8, ours: null, both: 9.7, half: 4.52 } };
    renderApp('/spel?visa=hornor-halvlek&klart=ja', { '/api/v1/bets/corner-halves': data({ markets: { half: { ...none, bets: 1 }, second: { ...none, bets: 1 } }, bets: [corner, first] }) });
    const row = await screen.findByRole('article', { name: 'Över 2,5 hörnor av Arsenal i andra halvlek' });
    expect(row).toHaveTextContent('Andra halvlek · ');
    expect(row).toHaveTextContent('Hörnor i halvleken4–1');
    expect(row).toHaveTextContent('Rätt odds enligt modellen');
    expect(row).toHaveTextContent('För laget räknar modellen med 3,0 hörnor i andra halvlek av 5,7 i hela matchen. Pinnacles odds säger 5,0 i hela matchen och lagens form 6,2.');
    expect(screen.getByRole('article', { name: 'Över 4,5 hörnor i första halvlek' })).toHaveTextContent('Modellen räknar med 4,5 hörnor i första halvlek av 9,7 i hela matchen. Ett av lagen spelar en match till innan');
    expect(shownView()).toBe('Hörnor per halvlek');
    const table = screen.getByRole('table', { name: 'Resultat för varje halvlek' });
    expect(table).toHaveTextContent('Första halvlek');
    expect(table).toHaveTextContent('Andra halvlek');
    expect(screen.queryByText('Slog sista oddset')).not.toBeInTheDocument();
    expect(screen.getByText(/Går båda bra är det ett bevis, inte två/)).toBeInTheDocument();
  });

  it('shows shots, what bet365 and the form of the teams say and what the bet was worth in the end', async () => {
    const shot: GoalBet = { ...bet, id: 'shots_blend_v1:m1:home', stat: 'totalShots', scope: 'home', line: 15.5, otherOdds: null, status: 'won', profit: 1.1, score: { home: 19, away: 8 }, shots: { bet365: 14.4, ours: 16.4, both: 15.37 }, closingMoved: { line: 16.5, odds: 1.8 }, worth: 0.052 };
    renderApp('/spel?visa=skott-lagform&klart=ja', { '/api/v1/bets/team-shots': data({ markets: { team: { ...none, bets: 1 } }, worth: { bets: 1, average: 0.052 }, bets: [shot] }) });
    const row = await screen.findByRole('article', { name: 'Över 15,5 skott av Arsenal' });
    expect(row).toHaveTextContent('Rätt odds enligt modellen2,00');
    expect(row).toHaveTextContent('Skott19–8');
    expect(row).toHaveTextContent('bet365:s egna odds säger 14,4 skott och vår uträkning av lagen 16,4. Modellen räknar med 15,4.');
    expect(row).toHaveTextContent('Enligt bet365:s sista odds, utan avgiften, var spelet värt +5,2 %.');
    expect(row).not.toHaveTextContent('Pinnacle');
    expect(shownView()).toBe('Skott med lagform');
    expect(screen.getByRole('table', { name: 'Resultat för varje typ av skottspel' })).toHaveTextContent('Ett lags skott');
    expect(screen.getByText(/Enligt bet365:s sista odds, utan avgiften, var 1 av spelen värda \+5,2 % i snitt/)).toBeVisible();
    expect(screen.getByText(/det mesta ser ut som tur/)).toBeVisible();
  });

  it('shows shots on target the same way, with their own name', async () => {
    const shot: GoalBet = { ...bet, id: 'targets_blend_v1:m1:home', stat: 'shotsOnGoal', scope: 'home', line: 4.5, otherOdds: null, status: 'won', profit: 1.1, score: { home: 7, away: 2 }, shots: { bet365: 4.6, ours: 5.4, both: 4.98 }, worth: 0.03 };
    renderApp('/spel?visa=skott-pa-mal-lagform&klart=ja', { '/api/v1/bets/team-targets': data({ markets: { team: { ...none, bets: 1 } }, worth: { bets: 1, average: 0.03 }, bets: [shot] }) });
    const row = await screen.findByRole('article', { name: 'Över 4,5 skott på mål av Arsenal' });
    expect(row).toHaveTextContent('Skott på mål7–2');
    expect(row).toHaveTextContent('bet365:s egna odds säger 4,6 skott på mål och vår uträkning av lagen 5,4. Modellen räknar med 5,0.');
    expect(row).toHaveTextContent('Enligt bet365:s sista odds, utan avgiften, var spelet värt +3,0 %.');
    expect(shownView()).toBe('Skott på mål med lagform');
    expect(screen.getByRole('table', { name: 'Resultat för varje typ av spel på skott på mål' })).toHaveTextContent('Ett lags skott på mål');
    expect(screen.getByText(/Att spelen ger vinst är inte bevisat/)).toBeVisible();
  });

  it('shows money back as neither won nor lost', async () => {
    const back: GoalBet = { ...bet, scope: 'handicap', side: 'away', line: 0, status: 'returned', profit: 0, score: { home: 1, away: 1 }, closingOdds: 2, worth: 0.01 };
    renderApp('/spel?visa=mal&klart=ja', { '/api/v1/bets/goals': data({ returned: 1, summary: { ...none, bets: 1, settled: 1, roi: 0, profit: 0 }, bets: [back] }) });
    const row = await screen.findByRole('article', { name: 'Chelsea 0' });
    expect(row).toHaveTextContent('Pengarna tillbaka');
    expect(row).toHaveTextContent('Det blev1–1');
    expect(row).toHaveTextContent('Vid oavgjort får man pengarna tillbaka.');
    expect(row).toHaveTextContent('Enligt Pinnacles sista odds var spelet värt +1,0 %.');
    expect(screen.getByText(/1 av dem gav pengarna tillbaka/)).toBeInTheDocument();
  });
});

import type { CountSummary, DailyBet, DailyResponse } from '../domain/count-bets';

const none: CountSummary = { closed: 0, beatClose: 0, closeGain: null, bets: 0, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };

/** A bet on shots at bet365, thirty hours before kickoff. */
export const dailyBet = (change: Partial<DailyBet> = {}): DailyBet => ({
  id: 'd', matchKey: 'sofascore:1', homeTeamKey: 'l:1', awayTeamKey: 'l:2', homeTeamName: 'Arsenal', awayTeamName: 'Chelsea', leagueName: 'Premier League', startTime: new Date(Date.now() + 30 * 3_600_000).toISOString(),
  model: 'teamShots', stat: 'totalShots', stage: '1d', window: '1d', scope: 'home', side: 'over', line: 12.5, book: 'bet365', odds: 2.1, otherOdds: null, probability: 0.5125, fairOdds: 1.9512, ev: 0.07625, expected: 13.4,
  placedAt: new Date().toISOString(), minutesBefore: 1800, status: 'open', actual: null, profit: null, closingOdds: null, closingMoved: null, score: null, worth: null, cornerLeague: false, latest: null, eventUrl: null, ...change,
});

export const dailyAnswer = (change: Partial<DailyResponse> = {}): DailyResponse => ({
  generatedAt: new Date().toISOString(), looks: [100, 300], verdict: { status: 'early', bets: null, next: 100 }, summary: none, worth: { bets: 0, average: null },
  stats: { totalShots: none, shotsOnGoal: none, cornerKicks: none }, books: { bet365: none, unibet: none }, leagues: { ordinary: none, corners: none }, curve: [], counts: { pending: change.bets?.length ?? 0, settled: 0 }, bets: [], hasMore: false, ...change,
});

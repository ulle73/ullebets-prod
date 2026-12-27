import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import type { GoalBets } from '../../domain/goal-bets';
import { GoalBetsPanel } from './GoalBetsPanel';

const bets: GoalBets = { home: 'Alfa', away: 'Beta', fetchedAt: null, three: [1.98, 3.4, 3.5], both: null, double: null, totals: [[2.5, 1.8, 1.89]], homeGoals: [], awayGoals: [], handicap: [], scores: [[5, 4, 200], [1, 0, 6.75]] };

function show(goalBets: GoalBets | null) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } });
  client.setQueryData(['match-prices', 'm1'], { matchKey: 'm1', eventUrl: null, goalBets, earlier: { home: [], away: [] }, lines: {} });
  return render(<QueryClientProvider client={client}><GoalBetsPanel matchKey="m1" /></QueryClientProvider>);
}

it('shows what a score ought to pay beside what Unibet pays, and the fee', () => {
  show(bets);
  expect(screen.getByText(/Oddsen hämtades vid okänd tid/)).toBeInTheDocument();
  expect(screen.getByRole('row', { name: /1–0/ })).toHaveTextContent('1–09 %10,736,7537 kr');
  expect(screen.getByRole('row', { name: /5–4/ })).toHaveTextContent('under 1 %—');
  fireEvent.click(screen.getByRole('button', { name: 'Handikapp' }));
  expect(screen.getByText('Unibet har inga sådana odds på matchen just nu.')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Övriga' }));
  expect(screen.getByRole('row', { name: /Alfa vinner utan insläppt mål/ })).toHaveTextContent('——');
});

it('has the bets on a half only when the answer holds them', () => {
  const { unmount } = show(bets);
  expect(screen.queryByRole('button', { name: 'Första halvlek' })).toBeNull();
  unmount();
  show({ ...bets, halves: { firstResult: [2.6, 2.1, 4.1], secondResult: null, firstGoal: null, bothHalves: null, firstBoth: null, secondBoth: null, homeHalf: null, awayHalf: null, breakAndEnd: null, firstTotals: [], secondTotals: [], firstHomeGoals: [], secondHomeGoals: [], firstAwayGoals: [], secondAwayGoals: [] } });
  fireEvent.click(screen.getByRole('button', { name: 'Första halvlek' }));
  expect(screen.getByRole('row', { name: /Alfa vinner halvleken/ })).toHaveTextContent('35 %2,862,609 kr');
  expect(screen.getByText(/prövade på 645 matcher/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Andra halvlek' }));
  expect(screen.getByText('Unibet har inga sådana odds på matchen just nu.')).toBeInTheDocument();
});

it('is hidden without odds', () => { expect(show(null).container).toBeEmptyDOMElement(); });

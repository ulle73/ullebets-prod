import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { playerChance, scorerChance } from '../../domain/goal-bets';
import { ScorersPanel } from './ScorersPanel';

function show(scorers?: [string, number][], more = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } });
  client.setQueryData(['match-prices', 'm1'], { matchKey: 'm1', eventUrl: null, earlier: { home: [], away: [] }, lines: {}, goalBets: { home: 'Alfa', away: 'Beta', fetchedAt: null, ...(scorers ? { scorers } : {}), ...more } });
  return render(<QueryClientProvider client={client}><ScorersPanel matchKey="m1" /></QueryClientProvider>);
}

it('shows the likeliest scorers with a chance lower than the odds suggest', () => {
  show(Array.from({ length: 10 }, (_, index): [string, number] => [`Spelare ${index}`, 2 + index]));
  expect(screen.getByRole('row', { name: /Spelare 0/ })).toHaveTextContent('Spelare 043 %2,00');
  expect(screen.getAllByRole('rowheader')).toHaveLength(8);
  fireEvent.click(screen.getByRole('button', { name: 'Visa alla 10' }));
  expect(screen.getAllByRole('rowheader')).toHaveLength(10);
  for (const price of [1.5, 2, 5, 20]) expect(scorerChance(price)).toBeLessThan(1 / price);
  expect(scorerChance(1.2)).toBe(1 / 1.2);
});

it('shows the chance of an assist when Unibet has odds on it', () => {
  show([['Skytt', 2]], { assists: [['Passare', 4]], involved: [['Skytt', 1.6]] });
  fireEvent.click(screen.getByRole('button', { name: 'Assist' }));
  // 1 / (1 + e^(0.7693 + 1.0045 ln 3)) = 0.133
  expect(screen.getByRole('row', { name: /Passare/ })).toHaveTextContent('Passare13 %4,00');
  expect(screen.getByText(/48 kr av 100/)).toBeInTheDocument();
  expect(playerChance('involved', 1.6)).toBeCloseTo(0.547, 3);
});

it('is hidden when an older answer has no scorers', () => { expect(show().container).toBeEmptyDOMElement(); });

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import type { CornerBets } from '../../domain/corner-bets';
import { CornerBetsPanel } from './CornerBetsPanel';

const none = { most: null, totals: [], home: [], away: [] };
const bets: CornerBets = {
  home: 'Alfa', away: 'Beta', fetchedAt: null, handicap: [[-2, 2.5, 7, 1.8]], first: none, second: none,
  whole: { most: null, totals: [[7.5, 1.3, 3.2], [8.5, 1.5, 2.4], [9.5, 1.85, 1.87], [10.5, 2.3, 1.55], [11.5, 3.1, 1.33]], home: [[5.5, 1.95, 1.77]], away: [[4.5, 2, 1.72]] },
};

function show(cornerBets: CornerBets | null) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } });
  client.setQueryData(['match-prices', 'm1'], { matchKey: 'm1', eventUrl: null, cornerBets, earlier: { home: [], away: [] }, lines: {} });
  return render(<QueryClientProvider client={client}><CornerBetsPanel matchKey="m1" /></QueryClientProvider>);
}

it('shows what a corner bet ought to pay beside what Unibet pays, and starts short on every choice', () => {
  show(bets);
  expect(screen.queryByRole('row', { name: /Över 11,5/ })).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: 'Visa alla 10' }));
  expect(screen.getByRole('row', { name: /Över 11,5/ })).toHaveTextContent('Över 11,5 hörnor29 %3,483,1011 kr');
  fireEvent.click(screen.getByRole('button', { name: 'Handikapp' }));
  expect(screen.getByRole('row', { name: /Alfa −2 35/ })).toHaveTextContent('2,8');
  expect(screen.getByText(/test på 611 matcher/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Flest hörnor' }));
  expect(screen.getByText('Unibet har inga sådana odds på matchen just nu.')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Antal hörnor' }));
  expect(screen.getByRole('button', { name: 'Visa alla 10' })).toBeInTheDocument();
});

it('is hidden without odds', () => { expect(show(null).container).toBeEmptyDOMElement(); });

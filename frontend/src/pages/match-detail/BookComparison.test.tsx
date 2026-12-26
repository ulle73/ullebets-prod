import { render, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { compareBooks, type OtherLines } from '../../domain/other-books';
import type { MarketOffer } from '../../domain/types';
import { BookComparison } from './BookComparison';
import { MarketView } from './MarketView';

const other: OtherLines = { at: '2026-12-26T14:00:00Z', rows: [
  { statKey: 'cornerKicks', scope: 'home', line: 3.5, over: 2, under: 1.73 }, { statKey: 'totalShots', scope: 'total', line: 25.5, over: 1.8, under: null }, { statKey: 'cornerKicks', scope: 'total', line: 9.5, over: 1.9, under: 1.9 },
] };
const offer = (change: Partial<MarketOffer>) => ({ statKey: 'cornerKicks', scope: 'home', period: 'ALL', line: 3.5, overOdds: 1.92, underOdds: 1.77, updatedAt: '2026-12-26T12:00:00Z', ...change }) as MarketOffer;
const average = { expected: 26, overProbability: 0.5, underProbability: 0.5, overEv: 0.05, underEv: null };
const offers = [offer({}), offer({ period: '1ST', overOdds: 9 }), offer({ statKey: 'totalShots', scope: 'total', line: 25.5, overOdds: 2.1, underOdds: null, average })];

describe('two bookmakers on the same line', () => {
  it('compares only the same line, side and period, and says who pays more', () => {
    const rows = compareBooks(offers, other);
    expect(rows.map((row) => [row.key, row.unibet, row.bet365, row.best])).toEqual([
      ['totalShots total 25.5 over', 2.1, 1.8, 'unibet'], ['cornerKicks total 9.5 over', null, 1.9, null], ['cornerKicks total 9.5 under', null, 1.9, null],
      ['cornerKicks home 3.5 over', 1.92, 2, 'bet365'], ['cornerKicks home 3.5 under', 1.77, 1.73, 'unibet'],
    ]);
    expect(rows[0]!.even).toBe(2);
    expect(rows[3]!.even).toBeNull();
  });

  it('names no winner when the odds were read far apart', () => {
    const old = offers.map((row) => ({ ...row, updatedAt: '2026-12-26T09:00:00Z' }));
    expect(compareBooks(old, other).every((row) => row.best === null)).toBe(true);
    render(<BookComparison offers={old} other={other} homeName="Hull" awayName="Leeds" />);
    expect(screen.getByText(/för långt isär/)).toBeInTheDocument();
  });

  it('shows the table, and nothing when no line is shared', () => {
    const { container, rerender } = render(<BookComparison offers={offers} other={other} homeName="Hull" awayName="Leeds" />);
    expect(screen.getByText(/Unibet betalar mest på 2 och bet365 på 1/)).toBeInTheDocument();
    expect(within(screen.getByRole('table')).getByRole('row', { name: 'Över 25,5 2,10 högst 1,80 2,00' })).toBeInTheDocument();
    rerender(<BookComparison offers={[]} other={other} homeName="Hull" awayName="Leeds" />);
    expect(container).toBeEmptyDOMElement();
    rerender(<BookComparison offers={offers} other={null} homeName="Hull" awayName="Leeds" />);
    expect(container).toBeEmptyDOMElement();
  });

  it('shows what the market thinks as chances', () => {
    render(<MarketView result={{ at: other.at, home: 0.224, draw: 0.241, away: 0.535, over25: 0.58 }} homeName="Hull" awayName="Leeds" />);
    for (const text of ['22 %', '24 %', '54 %']) expect(screen.getByText(text)).toBeInTheDocument();
    expect(screen.getByText(/Minst tre mål: 58 %/)).toBeInTheDocument();
  });
});

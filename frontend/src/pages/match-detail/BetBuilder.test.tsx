import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import type { MarketOffer, MatchDetailResponse } from '../../domain/types';
import { BetBuilder } from './BetBuilder';

function offer(changes: Partial<MarketOffer>): MarketOffer {
  const row = { statKey: 'cornerKicks', scope: 'total', period: 'ALL', line: 9.5, overOdds: 2, underOdds: 1.8, valueModel: 'count' as const, expected: 10.4,
    overProbability: 0.55, underProbability: 0.45, overEv: 0.1, underEv: -0.19, eventId: '1', sourceProvider: 'kambi', payloadKind: 'x', updatedAt: '2026-12-25T10:00:00Z', ...changes };
  return { ...row, offerKey: `${row.statKey}|${row.scope}|${row.period}|${row.line}` };
}

const history = [9, 12, 8].map((val) => ({ val, oppVal: 2 }));
const profile = { profileDate: null, generatedAt: null, sampleSize: 3, specials: {}, statistics: { for: { cornerKicks: { ALL: { history } } } } };

function show(offers: MarketOffer[], changes: Partial<MatchDetailResponse> = {}) {
  const data = { marketOffers: offers, actualStats: [], teamProfiles: { home: profile, away: null }, ...changes } as unknown as MatchDetailResponse;
  render(<BetBuilder data={data} homeName="Fulham" awayName="Brighton" />);
}

describe('bet builder', () => {
  it('writes out every line in every period with odds and value', () => {
    show([offer({}), offer({ line: 10.5 }), offer({ scope: 'home', line: 4.5 }), offer({ scope: 'away', line: 3.5 }), offer({ period: '1ST', line: 4.5 })]);
    const full = screen.getAllByRole('table').filter((table) => table.getAttribute('aria-label')?.includes('Hela matchen'));
    expect(full.map((table) => table.querySelector('caption')?.textContent)).toEqual(['Fulham', 'Totalt', 'Brighton']);
    expect(within(full[1]!).getAllByRole('rowheader').map((cell) => cell.textContent)).toEqual(['9,5', '10,5']);
    expect(within(full[1]!).getByRole('button', { name: 'Över 9,5 hörnor, Totalt, odds 2,00, EV +10,0 %' })).toHaveClass('is-plus');
    expect(within(full[1]!).getByRole('button', { name: 'Under 9,5 hörnor, Totalt, odds 1,80, EV −19,0 %' })).toHaveClass('is-minus');
    expect(screen.getByRole('table', { name: 'Hörnor, Första halvlek, Totalt' })).toBeInTheDocument();
  });

  it('shows chance, fair odds and earlier matches for a chosen line', async () => {
    show([offer({})]);
    await userEvent.click(screen.getByRole('button', { name: /Över 9,5 hörnor/ }));
    const detail = screen.getByRole('status');
    expect(detail).toHaveTextContent('55 %');
    expect(detail).toHaveTextContent('1,82');
    expect(detail).toHaveTextContent('Fulham hemma3 av 3');
  });

  it('keeps old formulas out of the list of value and says why', () => {
    show([offer({ statKey: 'yellowCards', line: 3.5, valueModel: 'formula', overEv: 0.3 })]);
    expect(within(screen.getByRole('region', { name: 'Alla +EV' })).getByText('Ingen lina har +EV med oddsen just nu.')).toBeInTheDocument();
    expect(screen.getByText(/gammal formel som träffat sämre/)).toBeInTheDocument();
  });

  it('hides the under column where none exists and shows odds without a model', () => {
    const unpriced = offer({ statKey: 'totalShots', underOdds: null, overEv: null });
    delete unpriced.valueModel;
    show([unpriced]);
    expect(screen.queryByRole('columnheader', { name: 'Under' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /EV saknas/ })).toBeInTheDocument();
    expect(screen.getByText('Ingen modell har räknat på den här matchen.')).toBeInTheDocument();
  });

  it('sorts value first and shows the result of a played match', () => {
    show([offer({ overEv: 0.02 }), offer({ line: 10.5, overEv: 0.2 })], { actualStats: [{ statKey: 'cornerKicks', period: 'ALL', scope: 'all', actualValue: 11, mappingConfidence: null }] });
    expect(within(screen.getByRole('region', { name: 'Alla +EV' })).getAllByRole('listitem').map((row) => row.textContent)).toEqual([
      expect.stringContaining('Över 10,5'), expect.stringContaining('Över 9,5')]);
    expect(screen.getByText('Blev 11')).toBeInTheDocument();
  });
});

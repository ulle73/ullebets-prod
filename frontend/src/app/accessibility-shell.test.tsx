import { fireEvent, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { renderApp } from '../test/render-app';

const summary = { closed: 0, beatClose: 0, closeGain: null, bets: 0, settled: 0, won: 0, expectedEv: null, roi: null, profit: null, low: null, high: null };
const emptyBets = { generatedAt: '2026-12-26T12:00:00Z', model: null, summary, counts: { pending: 0, settled: 0 }, curve: [], cells: [], bets: [], hasMore: false };

describe('shell information architecture', () => {
  it('shows every page in the menu, new and old', async () => {
    renderApp('/modell', { '/api/v1/bets': emptyBets });
    const primary = screen.getByRole('navigation', { name: 'Huvudnavigation' });
    expect(within(primary).getAllByRole('link').map((link) => link.textContent)).toEqual(
      ['Start', 'Spel', 'Matcher', 'Statistik', 'Modell', 'Översikt', 'Spel & resultat', 'Watchlist', 'Historik', 'Modell & proof', 'Systemstatus']);
    expect(within(primary).getByRole('link', { name: 'Modell & proof' })).toHaveAttribute('href', '/modell/gamla');
    expect(within(primary).getByRole('link', { current: 'page' })).toHaveTextContent('Modell');
    const older = await screen.findByRole('navigation', { name: 'Äldre modeller och teknik', hidden: true });
    expect(within(older).getByRole('link', { name: 'Systemstatus', hidden: true })).toHaveAttribute('href', '/systemstatus');
    expect(within(older).getByRole('link', { name: 'Jämför äldre modeller', hidden: true })).toHaveAttribute('href', '/modell/gamla');
  });

  it('opens the mobile match drawer on demand', async () => {
    renderApp('/oversikt');

    fireEvent.click(screen.getByRole('button', { name: 'Öppna matcher' }));

    expect(await screen.findByRole('dialog', { name: 'Dagens matcher' }, { timeout: 5_000 })).toBeInTheDocument();
  });
});

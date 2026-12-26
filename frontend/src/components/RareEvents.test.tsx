import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { RARE_EVENTS } from '../domain/rare-events';
import { MatchRareEvents } from './RareEvents';

describe('MatchRareEvents', () => {
  it('shows the chances of the league, and nothing for a league without enough matches', () => {
    const { container, rerender } = render(<MatchRareEvents leagueKey="la-liga" />);
    expect(screen.getByRole('region', { name: 'Straff och rött kort' })).toHaveTextContent(/La Liga.*27 %rättvist odds 3,6.*24 %rättvist odds 4,2/);
    rerender(<MatchRareEvents leagueKey="eredivisie" />);
    expect(container).toBeEmptyDOMElement();
  });

  it('keeps every chance between the measured share and the other leagues', () => {
    for (const row of RARE_EVENTS) for (const [chance, seen] of [[row.penalty, row.penalties], [row.red, row.reds]] as const) expect(Math.abs(chance - seen / row.matches)).toBeLessThan(0.05);
  });
});

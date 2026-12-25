import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { Lineup, LineupTeam } from '../../domain/lineup';
import { MatchLineups } from './MatchLineups';

const team: LineupTeam = {
  formation: '4-4-2', starters: [{ playerId: 1, name: 'A. Ett', position: 'F' }], bench: [],
  missing: [{ playerId: 3, name: 'C. Tre', doubtful: false }, { playerId: 4, name: 'D. Fyra', doubtful: true }],
};
const lineup: Lineup = { confirmed: false, seenAt: '2026-12-26T14:00:00Z', home: team, away: { ...team, missing: [] } };

describe('lineups on the match page', () => {
  it('shows nothing before anything is captured', () => {
    const { container } = render(<MatchLineups lineup={null} referee={null} homeName="Hemma" awayName="Borta" />);
    expect(container).toBeEmptyDOMElement();
  });
  it('says whether the lineup is confirmed', () => {
    const { rerender } = render(<MatchLineups lineup={lineup} referee={null} homeName="Hemma" awayName="Borta" />);
    expect(screen.getByText('Preliminära, inte bekräftade')).toBeInTheDocument();
    expect(screen.getByText('Osäkra').nextSibling).toHaveTextContent('D. Fyra');
    rerender(<MatchLineups lineup={{ ...lineup, confirmed: true }} referee={null} homeName="Hemma" awayName="Borta" />);
    expect(screen.getByText('Bekräftade 15:00')).toBeInTheDocument();
  });
  it('shows a referee without career counts', () => {
    render(<MatchLineups lineup={null} referee={{ name: 'Domare Ett', games: null, yellowPerGame: null }} homeName="Hemma" awayName="Borta" />);
    expect(screen.getByRole('region', { name: 'Domare' })).toHaveTextContent('Domare: Domare Ett');
    expect(screen.queryByText(/gula kort/)).not.toBeInTheDocument();
  });
});

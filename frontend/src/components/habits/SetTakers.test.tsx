import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { TeamHabits } from '../../domain/habits';
import { SetTakers } from './SetTakers';

const habits = { takers: { freeKicks: { playerId: 1, name: 'A. Stach', taken: 6, of: 10 }, penalties: [{ playerId: 2, name: 'D. Calvert-Lewin', taken: 3, scored: 2 }] } } as unknown as TeamHabits;
const lineup = { formation: null, bench: [], starters: [{ playerId: 2, name: 'D. Calvert-Lewin', position: 'F' }], missing: [{ playerId: 1, name: 'A. Stach', doubtful: false }] };

describe('takers of free kicks and penalties', () => {
  it('says when the usual taker is not playing', () => {
    render(<SetTakers sides={[{ name: 'Leeds', tone: 'home', habits, lineup }]} confirmed />);
    expect(screen.getByText('A. Stach')).toHaveClass('is-out');
    expect(screen.getByText('6 av lagets senaste 10 · borta')).toBeInTheDocument();
    expect(screen.getByText('2 mål på 3 · startar')).toBeInTheDocument();
    expect(screen.getByText('D. Calvert-Lewin')).not.toHaveClass('is-out');
  });

  it('leaves the lineup out on the team page', () => {
    render(<SetTakers sides={[{ name: 'Leeds', tone: 'home', habits }]} />);
    expect(screen.getByText('6 av lagets senaste 10')).toBeInTheDocument();
  });
});

import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import type { PastGame } from '../domain/team-stats';
import { PastGames } from './PastGames';

const game = (id: number, atHome: boolean, homeScore: number | null, awayScore: number | null, date = '2026-12-13'): PastGame => ({
  matchId: id, matchKey: `m${id}`, date, timestamp: null, opponentName: `Rival ${id}`, opponentTeamKey: `l:${id}`, homeScore, awayScore, atHome,
});
const show = (games: PastGame[]) => render(<MemoryRouter><PastGames title="Alla matcher" games={games} /></MemoryRouter>);

describe('the matches behind the numbers', () => {
  it("has the team's own goals first, also away", () => {
    show([game(1, false, 0, 6), game(2, true, 1, 2), game(3, true, null, null, '2025-11-30')]);
    const rows = screen.getAllByRole('row').slice(1).map((row) => row.textContent);
    expect(rows[0]).toMatch('Rival 113 dec., bortaV6–0');
    expect(rows[1]).toMatch('Rival 213 dec., hemmaF1–2');
    expect(rows[2]).toMatch('Rival 330 nov. 2025, hemmaMatch');
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });

  it('shows ten and the rest on request', () => {
    show(Array.from({ length: 14 }, (_, index) => game(index, true, 1, 0)));
    expect(screen.getAllByRole('row')).toHaveLength(11);
    fireEvent.click(screen.getByRole('button', { name: 'Visa alla 14' }));
    expect(screen.getAllByRole('row')).toHaveLength(15);
  });
});

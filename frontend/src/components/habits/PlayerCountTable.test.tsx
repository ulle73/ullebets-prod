import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { PlayerCounts } from '../../domain/habits';
import { PlayerCountChoice, PlayerCountTable, usePlayerCountChoice } from './PlayerCountTable';

const player = (playerId: number, name: string, fouls: number[], tackles: number[]): PlayerCounts => ({ playerId, name, position: 'M', matches: fouls.length, minutes: fouls.map(() => 80), fouls, fouled: fouls.map(() => 1), tackles });
const rows = [player(1, 'Jämn', [1, 1, 1, 1, 1], [4, 0, 0, 0, 0]), player(2, 'Ojämn', [6, 0, 0, 0, 0], [1, 1, 1, 1, 1]), player(3, 'Skadad', [9, 9, 9, 9, 9], [9, 9, 9, 9, 9])];

function Both() {
  const choice = usePlayerCountChoice();
  return <><PlayerCountChoice {...choice} players={rows} /><PlayerCountTable stat={choice.stat} line={choice.line} rows={rows.map((row) => ({ player: row, ...(row.playerId === 3 ? { note: 'borta', out: true } : {}) }))} /></>;
}
const names = () => screen.getAllByRole('rowheader').map((cell) => cell.textContent);

describe('PlayerCountTable', () => {
  it('ranks by the mean per match, puts the missing last and follows the choice', () => {
    render(<Both />);
    expect(names()).toEqual(['Ojämnmittfältare', 'Jämnmittfältare', 'Skadadmittfältare · borta']);
    expect(screen.getByRole('row', { name: /Ojämn/ })).toHaveTextContent('1,21 av 580');
    expect(screen.getByRole('img', { name: 'Fouls i de senaste matcherna, äldst först: 6, 0, 0, 0, 0' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Tacklingar' }));
    expect(names()[0]).toContain('Ojämn');
    fireEvent.click(screen.getByRole('button', { name: 'Över 1,5' }));
    expect(names()[0]).toContain('Jämn');
    expect(screen.getByRole('row', { name: /Jämn.*1 av 5/ })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Assist' })).not.toBeInTheDocument();
  });
});

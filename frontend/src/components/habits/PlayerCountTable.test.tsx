import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { PlayerCounts } from '../../domain/habits';
import { PlayerCountChoice, PlayerCountTable, usePlayerCountChoice } from './PlayerCountTable';

const player = (playerId: number, name: string, fouls: number[], tackles: number[]): PlayerCounts => ({ playerId, name, position: 'M', matches: fouls.length, minutes: fouls.map(() => 80), fouls, fouled: fouls.map(() => 1), tackles });
const rows = [player(1, 'Jämn', [1, 1, 1, 1, 1], [4, 0, 0, 0, 0]), player(2, 'Ojämn', [6, 0, 0, 0, 0], [1, 1, 1, 1, 1]), player(3, 'Skadad', [9, 9, 9, 9, 9], [9, 9, 9, 9, 9])];

function Both({ list = rows }: { list?: PlayerCounts[] }) {
  const choice = usePlayerCountChoice();
  return <><PlayerCountChoice {...choice} players={list} /><PlayerCountTable stat={choice.stat} line={choice.line} rows={list.map((row) => ({ player: row, ...(row.playerId === 3 ? { note: 'borta', out: true } : {}) }))} /></>;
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
    expect(screen.queryByRole('button', { name: 'Offside' })).not.toBeInTheDocument();
  });

  it('goes to over 0.5 for offsides, where the higher lines are rare', () => {
    render(<Both list={rows.map((row) => ({ ...row, offsides: [1, 0, 1, 0, 0] }))} />);
    fireEvent.click(screen.getByRole('button', { name: 'Över 1,5' }));
    fireEvent.click(screen.getByRole('button', { name: 'Offside' }));
    expect(screen.getByRole('button', { name: 'Över 0,5' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('row', { name: /Jämn.*2 av 5/ })).toBeInTheDocument();
  });
});

import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import type { Shooter } from '../../domain/habits';
import { ShooterNote, ShooterTable } from './ShooterTable';

it('warns about the chance only when a listed player is a substitute and a chance is shown', () => {
  const warning = 'Räkna med lägre chans för den som sitter på bänken.';
  const { rerender } = render(<ShooterNote line={0.5} shooters={[]} bench />);
  expect(screen.getByText(warning)).toBeInTheDocument();
  rerender(<ShooterNote line={0.5} shooters={[]} />);
  expect(screen.queryByText(warning)).toBeNull();
  rerender(<ShooterNote line={1.5} shooters={[]} bench />);
  expect(screen.queryByText(warning)).toBeNull();
});

it('gives the chance of a shot on target in the first quarter only where the line and the count were tested', () => {
  const shooter = { playerId: 1, name: 'Ett', position: 'F', matches: 10, shots: 20, onTarget: 9, matchesWithShot: 9, matchesOnTarget: 6, last: [2], lastOnTarget: [1], nextShot: 0.9, nextOnTarget: 0.5 } as Shooter;
  const { rerender } = render(<ShooterTable rows={[{ shooter }]} view="onTarget" line={0.5} />);
  expect(screen.getByRole('row', { name: /Ett.*50 % 2,00 10 % odds 9,9/ })).toBeInTheDocument();
  for (const [view, line] of [['shot', 0.5], ['onTarget', 1.5]] as const) {
    rerender(<ShooterTable rows={[{ shooter }]} view={view} line={line} />);
    expect(screen.queryByRole('columnheader', { name: 'Första kvarten' })).toBeNull();
  }
});

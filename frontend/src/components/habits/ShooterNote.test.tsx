import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { ShooterNote } from './ShooterTable';

it('warns about the chance only when a listed player is a substitute and a chance is shown', () => {
  const warning = 'Räkna med lägre chans för den som sitter på bänken.';
  const { rerender } = render(<ShooterNote line={0.5} shooters={[]} bench />);
  expect(screen.getByText(warning)).toBeInTheDocument();
  rerender(<ShooterNote line={0.5} shooters={[]} />);
  expect(screen.queryByText(warning)).toBeNull();
  rerender(<ShooterNote line={1.5} shooters={[]} bench />);
  expect(screen.queryByText(warning)).toBeNull();
});

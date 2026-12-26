import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { clock, gathered, hasXg, shotOutcome, shotSide, type MatchShot } from '../../domain/match-shots';
import { MatchShots } from './MatchShots';

const shot = (home: boolean, minute: number, more: Partial<MatchShot> = {}): MatchShot => ({ home, minute, added: null, player: `Spelare ${minute}`, kind: 'miss', situation: 'assisted', head: false, x: 10, y: 50, xg: 0.1, ...more });
const shots = [shot(true, 7, { kind: 'goal', xg: 0.5, situation: 'corner', head: true }), shot(true, 45, { added: 3, x: 30 }), shot(false, 46, { kind: 'blocked-off-line' }), shot(false, 62, { kind: 'own', xg: null })];

describe('så gick matchen', () => {
  it('räknar inte självmål som skott och räknar räddat på linjen som på mål', () => {
    expect(shotSide(shots, true)).toMatchObject({ shots: 2, onTarget: 1, inBox: 1 });
    expect(shotSide(shots, false)).toMatchObject({ shots: 1, onTarget: 1, inBox: 1 });
    expect(shotOutcome(shots[0]!)).toBe('mål, efter hörna, nick');
    expect(shotOutcome(shots[3]!)).toBe('självmål');
  });

  it('håller isär slutet av första halvlek och början av andra', () => {
    expect(clock(shots[1]!)).toBeLessThan(clock(shots[2]!));
    expect(clock(shot(true, 90, { added: 4 }))).toBe(94);
    expect(gathered(shots, true).map((step) => step.total)).toEqual([0.5, 0.6]);
  });

  it('visar siffrorna, den största chansen och alla avslut på begäran', async () => {
    render(<MatchShots data={{ shots, redCards: [{ home: false, minute: 55, added: null, player: 'Röd' }] }} homeName="Hemma" awayName="Borta" />);
    expect(screen.getByRole('row', { name: '2 Skott 1' })).toBeInTheDocument();
    expect(screen.getByRole('row', { name: '0,60 xG 0,10' })).toBeInTheDocument();
    expect(screen.getByRole('img', { name: 'Borta: 2 avslut, 1 mål' })).toBeInTheDocument();
    expect(screen.getByText(/Matchens största chans/)).toBeInTheDocument();
    expect(screen.getByText(/Rött kort 55′ Röd, Borta/)).toBeInTheDocument();
    const best = screen.getByRole('table', { name: 'Största chanserna' });
    expect(within(best).queryByText(/Självmål/)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Visa alla 4 avslut' }));
    expect(within(screen.getByRole('table', { name: 'Alla avslut' })).getByText('Självmål av Hemma')).toBeInTheDocument();
  });

  it('visar målen i en liga utan xG', () => {
    const bare = shots.map((row) => ({ ...row, xg: null }));
    expect(hasXg(bare)).toBe(false);
    render(<MatchShots data={{ shots: bare, redCards: [] }} homeName="Hemma" awayName="Borta" />);
    expect(screen.getByRole('table', { name: 'Målen' })).toBeInTheDocument();
    expect(screen.queryByText('När chanserna kom')).not.toBeInTheDocument();
    expect(screen.queryByRole('row', { name: /xG/ })).not.toBeInTheDocument();
  });
});

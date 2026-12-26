import { expect, it } from 'vitest';
import { resultChance } from './live-goals';

it('gives the same chances as the tested count', () => {
  // From chances(final(...)) in scripts/offline_v2/test_live_goals.py.
  for (const [before, minute, goals, expected] of [
    [[1.5, 1.2], 0, [0, 0], [0.44272, 0.25268, 0.3046]],
    [[1.5, 1.2], 60, [1, 0], [0.7529, 0.19336, 0.05375]],
    [[2.4, 0.7], 85, [0, 2], [0.001, 0.02307, 0.97594]],
    [[0.9, 1.9], 60, [1, 0], [0.56596, 0.29172, 0.14232]],
  ] as [[number, number], number, [number, number], number[]][]) {
    const real = resultChance({ before, minute, goals });
    [real.home, real.draw, real.away].forEach((chance, index) => expect(chance).toBeCloseTo(expected[index]!, 4));
  }
});

it('stays sensible at the ends', () => {
  for (const before of [[0.6, 0.6], [5, 0.7]] as [number, number][]) {
    for (const minute of [0, 85]) {
      const { home, draw, away } = resultChance({ before, minute, goals: [9, 0] });
      expect(home + draw + away).toBeCloseTo(1, 9);
      expect(home).toBeGreaterThan(0.99);
    }
  }
  const early = resultChance({ before: [1.5, 1.2], minute: 0, goals: [1, 0] });
  const late = resultChance({ before: [1.5, 1.2], minute: 85, goals: [1, 0] });
  expect(late.home).toBeGreaterThan(early.home);
});

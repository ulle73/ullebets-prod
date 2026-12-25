import { describe, expect, it } from 'vitest';
import { chanceOver, shotsLeft } from './live-shots';

describe('shots left in a match', () => {
  it('gives the same numbers as the tested Python rule', () => {
    const left = shotsLeft({ before: 13, minute: 60, lead: -1, soFar: 8 });
    expect(left).toBeCloseTo(6.1987, 3);
    expect(chanceOver(left, 8, 12.5)).toBeCloseTo(0.6796, 3);
  });

  it('expects more from the team that trails and less from the one that leads', () => {
    const left = (lead: number) => shotsLeft({ before: 13, minute: 60, lead, soFar: 8 });
    expect(left(-1)).toBeGreaterThan(left(0));
    expect(left(0)).toBeGreaterThan(left(1));
    expect(left(5)).toBe(left(2));
  });

  it('is certain once the line is passed', () => {
    expect(chanceOver(3, 13, 12.5)).toBe(1);
  });
});

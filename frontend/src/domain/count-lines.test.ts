import { describe, expect, it } from 'vitest';
import { countOver, hasLines, testedLines } from './count-lines';

describe('chance over a line of tackles or throw-ins', () => {
  it('gives the same numbers as the tested Python rule', () => {
    expect(countOver('totalTackle', 16.2, 15.5)).toBeCloseTo(0.530205, 5);
    expect(countOver('totalTackle', 16.2, 19.5)).toBeCloseTo(0.238987, 5);
    expect(countOver('throwIns', 18.4, 15.5)).toBeCloseTo(0.680673, 5);
    expect(countOver('throwIns', 21, 21.5)).toBeCloseTo(0.439899, 5);
  });

  it('offers only what was tested', () => {
    expect(testedLines(16.2)).toEqual([13.5, 14.5, 15.5, 16.5, 17.5, 18.5, 19.5]);
    expect((['totalTackle', 'throwIns', 'goalKicks', 'fouls', 'yellowCards', 'offsides'] as const).filter(hasLines)).toEqual(['totalTackle', 'throwIns']);
  });
});

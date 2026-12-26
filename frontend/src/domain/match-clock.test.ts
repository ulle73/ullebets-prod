import { describe, expect, it } from 'vitest';
import { matchStage, minuteNow } from './match-clock';

const start = Date.parse('2026-12-26T08:40:00Z');
const match = { startTime: '2026-12-26T08:40:00Z', state: 'upcoming' } as const;
const after = (minutes: number) => start + minutes * 60_000;

describe('match clock', () => {
  it('knows a match has started before its result is in', () => {
    expect([-1, 0, 119, 120].map((minutes) => matchStage(match, after(minutes)))).toEqual([null, 'live', 'live', 'waiting']);
    expect(matchStage({ ...match, state: 'finished' }, after(30))).toBeNull();
    expect(matchStage({ ...match, state: 'postponed' }, after(30))).toBeNull();
    expect(matchStage({ ...match, startTime: null }, after(30))).toBeNull();
  });

  it('takes the break off the minute', () => {
    expect([-5, 20, 50, 62, 63, 78, 115, 130].map((minutes) => minuteNow(match, after(minutes)))).toEqual([null, 20, 45, 45, 45, 60, 90, null]);
  });
});

import { describe, expect, it } from 'vitest';
import type { MarketOffer } from '../../domain/types';
import { shotForecast } from './shot-forecast';

const offer = { statKey: 'totalShots', scope: 'home', period: 'ALL', line: 12.5, valueModel: 'count', expected: 11 } as MarketOffer;

describe('shot forecast', () => {
  it('uses model 218 when it has priced the match, otherwise the model of today', () => {
    const average = { expected: 13, overProbability: 0.5, underProbability: 0.5, overEv: 0, underEv: 0 };
    expect(shotForecast([{ ...offer, average }], [], 'home')).toBe(13);
    expect(shotForecast([offer], [], 'home')).toBe(11);
    expect(shotForecast([offer], [], 'away')).toBeNull();
  });
});

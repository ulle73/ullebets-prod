import { expect, it } from 'vitest';
import { betCount, type CountBet } from './count-bets';

it('counts a bet once however many times it was placed', () => {
  const bet = (stat: string, model = 'average_218') => ({ stat, model }) as CountBet;
  expect(betCount([bet('totalShots')])).toBe('1 spel på papper');
  expect(betCount([bet('totalShots'), bet('totalShots'), bet('totalShots', 'count_model_v1')])).toBe('1 spel på papper, lagt 3 gånger');
  expect(betCount([bet('totalShots'), bet('shotsOnGoal'), bet('shotsOnGoal')])).toBe('2 spel på papper, lagda 3 gånger');
});

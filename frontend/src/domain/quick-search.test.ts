import { describe, expect, it } from 'vitest';
import { fit } from './quick-search';

describe('quick search', () => {
  it('finds a name by the start of its words, without accents, and by initials', () => {
    expect(fit('man u', 'Manchester United')).toBe(2);
    expect(fit('atletico', 'Atlético Madrid')).toBe(3);
    expect(fit('sao', 'São Paulo')).toBe(3);
    expect(fit('madrid', 'Real Madrid')).toBe(2);
    expect(fit('psg', 'Paris Saint-Germain')).toBe(1);
    expect(fit('ester', 'Manchester United')).toBe(0);
    expect(fit(' ', 'Arsenal')).toBe(0);
  });
});

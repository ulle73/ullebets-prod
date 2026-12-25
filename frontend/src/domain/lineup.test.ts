import { describe, expect, it } from 'vitest';
import { lineupNote, type LineupTeam } from './lineup';

const team: LineupTeam = {
  formation: '4-4-2', starters: [{ playerId: 1, name: 'Ett', position: 'F' }], bench: [{ playerId: 2, name: 'Två' }],
  missing: [{ playerId: 3, name: 'Tre', doubtful: false }, { playerId: 4, name: 'Fyra', doubtful: true }],
};

describe('what the lineup says about a shooter', () => {
  it('is certain when the lineup is confirmed', () => {
    expect([1, 2, 3, 9].map((id) => lineupNote(team, true, id))).toEqual([{ note: 'startar' }, { note: 'på bänken' }, { note: 'borta', out: true }, { note: 'inte med', out: true }]);
  });
  it('leaves room for change when it is preliminary', () => {
    expect([1, 3, 4, 9].map((id) => lineupNote(team, false, id))).toEqual([{ note: 'väntas starta' }, { note: 'borta', out: true }, { note: 'osäker' }, { note: 'väntas inte starta' }]);
  });
  it('says nothing without a lineup', () => { expect(lineupNote(undefined, false, 1)).toEqual({}); });
});

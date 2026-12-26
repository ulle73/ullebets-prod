import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { MatchSummary } from '../domain/types';
import { ChoiceOrList } from './Choice';
import { TeamMatches } from './TeamMatches';

const HOUR = 3_600_000;
const match = (id: number, opponent: string, hours: number): MatchSummary => ({
  matchKey: `sofascore:${id}`, sourceMatchId: id, sourceDate: '2026-12-26', startTime: new Date(Date.now() + hours * HOUR).toISOString(), leagueKey: 'l', leagueName: 'L',
  homeTeamKey: 'l:1', awayTeamKey: `l:${id}`, homeTeamName: 'Leeds', awayTeamName: opponent, statusType: 'notstarted', state: 'upcoming', homeScore: null, awayScore: null, resultFetchedAt: null,
});

describe('next matches of a team', () => {
  it('keeps the match that has begun, but not an old one without a result', () => {
    render(<MemoryRouter><TeamMatches teamKey="l:1" recent={[]} matches={[match(4, 'Everton', 90), match(3, 'Villa', -1), match(2, 'Burnley', -3), match(5, 'Fulham', -200)]} /></MemoryRouter>);
    const rows = screen.getAllByRole('listitem').map((row) => row.textContent);
    expect(rows).toHaveLength(3);
    expect(rows[0]).toMatch(/Burnley.*Väntar på resultat$/);
    expect(rows[1]).toMatch(/Villa.*Pågår$/);
    expect(rows[2]).toMatch(/Everton.*hemma$/);
  });
});

describe('a filter on a phone', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('is a list with the same choices', () => {
    vi.stubGlobal('matchMedia', () => ({ matches: true, addEventListener: () => undefined, removeEventListener: () => undefined }));
    const change = vi.fn();
    render(<ChoiceOrList label="Typ av spel" value="" options={[['', 'Alla'], ['skott', 'Skott']]} onChange={change} />);
    fireEvent.change(screen.getByLabelText('Typ av spel'), { target: { value: 'skott' } });
    expect(change).toHaveBeenCalledWith('skott');
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });
});

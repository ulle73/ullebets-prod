import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { MatchupEntry } from '../../domain/types';
import { MatchupList } from './MatchupList';

const row = (index: number, condition: 'OVER' | 'UNDER') => ({ entryKey: `${condition}${index}`, condition, statKey: 'cornerKicks', statLabel: `Hörnor ${index}`, scope: 'home', homeTeamName: 'Arsenal', awayTeamName: 'Chelsea',
  period: '1ST', periodLabel: 'Första halvlek', score: 97.7, leagueBaseline: 4.49, rankingWindowMatches: 12, evaluation: null }) as unknown as MatchupEntry;

describe('MatchupList', () => {
  it('shows the first five each way and the rest on demand', () => {
    render(<MatchupList rows={[...Array.from({ length: 7 }, (_, i) => row(i, 'OVER')), row(1, 'UNDER')]} />);
    const over = within(screen.getByRole('region', { name: 'Fler än snittet' }));
    expect(over.getAllByRole('listitem')).toHaveLength(5);
    expect(over.getAllByRole('listitem')[0]).toHaveTextContent('Hörnor 0Arsenal · Första halvlek. Ligans snitt 4,597,7');
    fireEvent.click(screen.getByRole('button', { name: 'Visa alla 8' }));
    expect(over.getAllByRole('listitem')).toHaveLength(7);
    expect(screen.queryByRole('button', { name: /Visa alla/ })).not.toBeInTheDocument();
  });
});

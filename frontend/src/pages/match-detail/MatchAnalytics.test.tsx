import { fireEvent, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import type { MatchDetailResponse, TeamStatRow } from '../../domain/types';
import { renderApp } from '../../test/render-app';

function stat(period: 'ALL' | '1ST', homeForValue: number): TeamStatRow {
  return {
    statKey: 'totalShots',
    period,
    homeValue: homeForValue,
    awayValue: 10.6,
    homeRank: 3,
    awayRank: 16,
    homeLeagueAverage: 11.7,
    awayLeagueAverage: 11.7,
    homeForValue,
    homeAgainstValue: 10.8,
    awayForValue: 10.6,
    awayAgainstValue: 11.7,
    homeForRank: 3,
    homeAgainstRank: 15,
    awayForRank: 16,
    awayAgainstRank: 11,
    homeForLeagueAverage: 11.7,
    homeAgainstLeagueAverage: 11.7,
    awayForLeagueAverage: 11.7,
    awayAgainstLeagueAverage: 11.7,
  };
}

const detail: MatchDetailResponse = {
  match: {
    matchKey: 'sofascore:123',
    sourceMatchId: 123,
    sourceDate: '2026-08-09',
    startTime: '2026-08-09T18:00:00Z',
    leagueKey: 'test-league',
    leagueName: 'Brasileirão Betano',
    homeTeamKey: 'home',
    awayTeamKey: 'away',
    homeTeamName: 'Cruzeiro',
    awayTeamName: 'Mirassol',
    homeTeamImageUrl: '/images/home.png',
    awayTeamImageUrl: '/images/away.png',
    statusType: 'notstarted',
    state: 'upcoming',
    homeScore: null,
    awayScore: null,
    resultFetchedAt: null,
  },
  matchups: [],
  matchupSource: 'missing',
  leagueAverageMatchups: [],
  checkpoints: [],
  teamStats: [stat('ALL', 14.9), stat('1ST', 7.1)],
  result: null,
  actualStats: [],
  marketOffers: [],
  teamProfiles: {
    home: {
      profileDate: 'current',
      generatedAt: '2026-08-09T12:00:00Z',
      sampleSize: 10,
      specials: {
        shotsPerMinute: {
          for: { leading: 0.11, tied: 0.19, trailing: 0.22 },
          against: { leading: 0.08, tied: 0.17, trailing: 0.15 },
        },
        shotsPerTenMinutes: {
          for: {
            '0-10': 1.88, '11-20': 0.64, '21-30': 1.92, '31-40': 0.6, '41-50': 1.56,
            '51-60': 1, '61-70': 1.68, '71-80': 0.64, '81-90': 1.8,
          },
          against: {
            '0-10': 1.56, '11-20': 1.56, '21-30': 1.2, '31-40': 0.96, '41-50': 1.2,
            '51-60': 0.84, '61-70': 1.08, '71-80': 1.04, '81-90': 1.16,
          },
        },
        firstGoal: {
          scoreFirstPercentage: 0.727,
          concedeFirstPercentage: 0.273,
          averageTimeScoredFirst: 28.2,
          averageTimeConcededFirst: 24.1,
          'rank-scoreFirstPercentage': 9,
          'rank-concedeFirstPercentage': 15,
        },
        leagueAverage: {
          shotsPerMinute: {
            for: { leading: 0.15, tied: 0.14, trailing: 0.14 },
            against: { leading: 0.15, tied: 0.14, trailing: 0.14 },
          },
          shotsPerTenMinutes: {
            for: { '0-10': 1.1, '11-20': 1, '21-30': 1.2 },
            against: { '0-10': 1, '11-20': 1.1, '21-30': 1.1 },
          },
          firstGoal: {},
        },
      },
    },
    away: {
      profileDate: 'current',
      generatedAt: '2026-08-09T12:00:00Z',
      sampleSize: 10,
      specials: {
        shotsPerMinute: {
          for: { leading: 0.08, tied: 0.17, trailing: 0.15 },
          against: { leading: 0.11, tied: 0.19, trailing: 0.22 },
        },
        shotsPerTenMinutes: {
          for: {
            '0-10': 1.04, '11-20': 1.16, '21-30': 1.56, '31-40': 0.56, '41-50': 1.56,
            '51-60': 0.96, '61-70': 1.2, '71-80': 0.84, '81-90': 1.36,
          },
          against: {
            '0-10': 1.36, '11-20': 1.08, '21-30': 1.4, '31-40': 0.88, '41-50': 1.08,
            '51-60': 1.2, '61-70': 1, '71-80': 1.04, '81-90': 1.32,
          },
        },
        firstGoal: {
          scoreFirstPercentage: 0.241,
          concedeFirstPercentage: 0.282,
          averageTimeScoredFirst: 24.1,
          averageTimeConcededFirst: 28.2,
          'rank-scoreFirstPercentage': 16,
          'rank-concedeFirstPercentage': 1,
        },
        leagueAverage: {
          shotsPerMinute: {
            for: { leading: 0.15, tied: 0.14, trailing: 0.14 },
            against: { leading: 0.15, tied: 0.14, trailing: 0.14 },
          },
          shotsPerTenMinutes: {
            for: { '0-10': 1.1, '11-20': 1, '21-30': 1.2 },
            against: { '0-10': 1, '11-20': 1.1, '21-30': 1.1 },
          },
          firstGoal: {},
        },
      },
    },
  },
};

describe('match analytics page', () => {
  it('renders the selected statistics design from one match request', async () => {
    const user = userEvent.setup();
    const { fetchMock } = renderApp('/matcher/sofascore%3A123', {
      '/api/v1/matches/match-123': detail,
    });

    expect(await screen.findByRole('heading', { name: 'Cruzeiro mot Mirassol' }, { timeout: 15_000 })).toBeInTheDocument();
    expect(fetchMock.mock.calls[0]?.[0]).toBe('/api/v1/matches/match-123');
    expect(screen.getByRole('img', { name: 'Cruzeiro klubbmärke' }).querySelector('img')).toHaveAttribute('src', '/images/teams/home.png');
    expect(screen.getByRole('img', { name: 'Mirassol klubbmärke' }).querySelector('img')).toHaveAttribute('src', '/images/teams/away.png');

    const comparison = screen.getByRole('table', { name: 'Lagstatistik för och emot' });
    expect(document.title).toBe('Cruzeiro mot Mirassol · Ullebets');
    expect(within(comparison).getAllByRole('columnheader')).toHaveLength(3);
    expect(within(comparison).getByText('För')).toBeInTheDocument();
    expect(within(comparison).getByText('Emot')).toBeInTheDocument();
    expect(within(comparison).getByText('Skott')).toBeInTheDocument();
    expect(within(comparison).getByText('CRU +4,3')).toBeInTheDocument();
    expect(within(comparison).getByText('MIR +0,9')).toBeInTheDocument();

    expect(screen.queryByRole('region', { name: 'Lagens vanor' })).not.toBeInTheDocument();
    expect(screen.queryByRole('region', { name: 'Räkna live' })).not.toBeInTheDocument();
    expect(screen.getAllByRole('figure', { name: /Skottempo/i })).toHaveLength(3);
    expect(within(screen.getByRole('region', { name: 'Skott beroende på ställningen' })).getByRole('group', { name: 'Hur bra skotten är' })).toHaveTextContent('I underläge−10 %Lika−3 %I ledning+14 %');
    expect(screen.getByRole('figure', { name: 'Cruzeiro skott per 10 minuter' })).toBeInTheDocument();
    expect(screen.getByRole('figure', { name: 'Mirassol skott per 10 minuter' })).toBeInTheDocument();
    expect(screen.getByRole('group', { name: /Första målet kommer i snitt/ })).toBeInTheDocument();
    expect(screen.getAllByText("28,2'")).toHaveLength(2);

    const jumps = within(screen.getByRole('navigation', { name: 'Hoppa på sidan' })).getAllByRole('button');
    expect(jumps.map((button) => button.textContent)).toEqual(['Statistik', 'Ställning']);
    const jumped = vi.fn();
    Element.prototype.scrollIntoView = jumped;
    await user.click(jumps[1]!);
    expect(jumped.mock.contexts[0]).toBe(document.getElementById('stallning'));
    expect(document.getElementById('stallning')).toHaveFocus();

    await user.click(screen.getByRole('button', { name: 'Första halvlek' }));
    expect(within(comparison).getByText('7,1')).toBeInTheDocument();
    const requested = fetchMock.mock.calls.map(([input]) => (typeof input === 'string' ? input : input instanceof URL ? input.href : input.url));
    expect(requested.filter((url) => url.startsWith('/api/v1/matches/'))).toHaveLength(1);
    // The only other requests are our own bets on this match, at each bookmaker.
    expect(requested.filter((url) => !url.startsWith('/api/v1/matches/')).every((url) => /^\/api\/v1\/bets(\/bet365)?\?/.test(url))).toBe(true);

    // The older models' forecasts are slow. Nothing asked for them above, only the tab that shows them does.
    await user.click(screen.getByRole('tab', { name: 'Odds' }));
    expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining('/forecasts/'), expect.anything());
    expect(screen.getByText('Inga odds hämtade än')).toBeInTheDocument();

    await user.click(screen.getByRole('tab', { name: 'Backtest' }));
    expect(screen.getByText('Ingen matchup-ranking')).toBeInTheDocument();
  }, 15_000);

  it('leaves out the panels that would be empty in a league without stored shots, and says why', async () => {
    const habits = { version: 'habits_v1', matches: 15, shotMaps: { have: 0, of: 10 }, traits: { fouls: { value: 9, leagueAverage: 11, expected: 9, matches: 15, clear: true, rank: 20, teams: 20 } }, form: {}, shooters: [] };
    const bare = { profileDate: 'current', generatedAt: '2026-08-09T12:00:00Z', sampleSize: 10, specials: { habits } };
    renderApp('/matcher/sofascore%3A123', { '/api/v1/matches/match-123': { ...detail, teamProfiles: { home: bare, away: bare } } });

    expect(await screen.findByText('Allt är inte hämtat än.', undefined, { timeout: 15_000 })).toBeInTheDocument();
    for (const name of ['Skyttar', 'Skott beroende på ställningen', 'Skott per 10 min', 'Första målet']) expect(screen.queryByRole('heading', { name })).toBeNull();
    const jumps = within(screen.getByRole('navigation', { name: 'Hoppa på sidan' })).getAllByRole('button').map((button) => button.textContent);
    expect(jumps).toEqual(['Lagen', 'Statistik']);
  }, 20_000);

  it('shows habits, shooters and the live count only when the habits are calculated', async () => {
    const trait = (value: number, clear: boolean) => ({ value, leagueAverage: 13, expected: value, matches: 15, clear, rank: 1, teams: 20 });
    const habits = (shots: number, name: string) => ({
      version: 'habits_v1', matches: 15, goals: { home: 1.5, away: 1.2, scored: shots / 14, given: 1 }, nextCounts: { fouls: { home: 11, away: 12, own: 0, drawn: 0 }, totalTackle: { home: 16.2, away: 16.2, own: 0, drawn: 0 }, throwIns: { home: 21, away: 18.4, own: 0, drawn: 0 } },
      takers: name === 'Hemma' ? { freeKicks: { playerId: 2, name: 'F. Skytt', taken: 6, of: 10 }, penalties: [{ playerId: 3, name: 'S. Traff', taken: 3, scored: 2 }] } : null,
      booked: [{ playerId: 1, name: `${name} 1`, position: 'F', matches: 3, cards: 1, last: [0, 1, 0], order: 0.12 }], traits: { shots: trait(shots, shots > 15), shotsAgainst: trait(13, false) }, form: {},
      shooters: Array.from({ length: 6 }, (_, index) => ({ playerId: index, name: `${name} ${index + 1}`, position: 'F', matches: 10, shots: 20, onTarget: 9, matchesWithShot: 9, matchesOnTarget: 5, last: [1], lastOnTarget: [1], nextShot: 0.8 - index / 10, nextOnTarget: 0.4 })),
    });
    const { home, away } = detail.teamProfiles;
    const user = userEvent.setup();
    renderApp('/matcher/sofascore%3A123', { '/api/v1/matches/match-123': { ...detail, teamProfiles: {
      home: { ...home, specials: { ...home?.specials, habits: habits(17, 'Hemma') } },
      away: { ...away, specials: { ...away?.specials, habits: habits(12, 'Borta') } },
    } } });

    const keys = await screen.findByRole('region', { name: 'Matchen i korthet' }, { timeout: 15_000 });
    expect(keys).toHaveTextContent('Skjuter mycket');
    expect(within(keys).getAllByText('Hör inte till det mesta eller minsta i ligan i något vi mäter.')).toHaveLength(1);
    // The same thing is not said twice on the page.
    expect(screen.queryByRole('region', { name: 'Det här sticker ut' })).not.toBeInTheDocument();

    // Every shortcut leads to a part that is on the page.
    const jumps = within(screen.getByRole('navigation', { name: 'Hoppa på sidan' })).getAllByRole('button').map((button) => button.textContent);
    expect(jumps).toEqual(['Lagen', 'Väntat', 'Skyttar', 'Kort', 'Live', 'Statistik', 'Ställning']);
    for (const id of ['lagen', 'vantat', 'skyttar', 'kort', 'live', 'lagstatistik', 'stallning']) expect(document.getElementById(id)).not.toBeNull();
    expect(screen.getByRole('region', { name: 'Får kort oftare än andra' })).toHaveTextContent('1 av 3');

    const expected = screen.getByRole('region', { name: 'Väntat i matchen' });
    expect(within(expected).getAllByText('Över')[0]!.nextElementSibling).toHaveTextContent('45 %');
    await user.selectOptions(within(expected).getAllByLabelText('Lina')[0]!, '19.5');
    expect(within(expected).getAllByText('Över')[0]!.nextElementSibling).toHaveTextContent('24 %rättvist odds 4,18');
    await user.click(within(expected).getByRole('button', { name: 'Inkast' }));
    expect(within(expected).getAllByText('Över')[0]!.nextElementSibling).toHaveTextContent('44 %');

    const shooters = screen.getByRole('region', { name: 'Skyttar' });
    expect(within(shooters).queryByText('Hemma 6')).not.toBeInTheDocument();
    expect(shooters).toHaveTextContent('Flest frisparkarF. Skytt6 av lagets senaste 10Har slagit straffS. Traff2 mål på 3');
    await user.click(within(shooters).getByRole('button', { name: 'Visa alla skyttar' }));
    expect(within(shooters).getByText('Hemma 6')).toBeInTheDocument();

    const live = screen.getByRole('region', { name: 'Räkna live' });
    const final = () => Number(within(live).getAllByText('Väntat slutantal')[0]!.nextElementSibling!.textContent.replace(',', '.'));
    const level = final();
    const [, awayGoals] = within(live).getAllByLabelText('Mål');
    await user.clear(awayGoals!);
    await user.type(awayGoals!, '1');
    expect(final()).toBeGreaterThan(level);

    const chance = (index: number) => Number.parseInt(within(live).getByText('Så slutar matchen').nextElementSibling!.querySelectorAll('dd')[index]!.textContent, 10);
    expect(chance(2)).toBeGreaterThan(chance(0));
    expect(Math.abs(chance(0) + chance(1) + chance(2) - 100)).toBeLessThanOrEqual(1);
    expect(within(live).getByRole('link', { name: 'Vem gör nästa mål?' })).toHaveAttribute('href', '/statistik?visa=ledningar&fraga=nasta&minut=60');
    // Outside the tested minutes no chance is shown.
    const clock = within(live).getByRole('slider');
    for (const [minute, shown] of [['10', false], ['15', true], ['75', true], ['80', false]] as const) {
      fireEvent.change(clock, { target: { value: minute } });
      expect(within(live).queryByText('Oavgjort') !== null).toBe(shown);
    }
  }, 15_000);
});

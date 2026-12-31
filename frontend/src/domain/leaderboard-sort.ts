import type { LeaderboardModel } from './count-bets';

/** Fewer bets than this and an average or a share says more about luck than about the model. */
export const FEW = 10;

type Sort = { name: string; value: (row: LeaderboardModel) => number | null; /** How many bets an average or a share is worked out on. Sums and counts have none. */ on?: (row: LeaderboardModel) => number };
const share = (part: number, whole: number) => (whole ? part / whole : null);

export const leaderSorts = {
  close: { name: 'Slog sista oddset, snitt', value: (row) => row.close?.average ?? null, on: (row) => row.close?.bets ?? 0 },
  share: { name: 'Slog sista oddset, andel spel', value: (row) => (row.close ? share(row.close.beat, row.close.bets) : null), on: (row) => row.close?.bets ?? 0 },
  worth: { name: 'Värde utan avgift', value: (row) => row.worth.average, on: (row) => row.worth.bets },
  profit: { name: 'Resultat', value: (row) => row.profit },
  roi: { name: 'Resultat per spel', value: (row) => row.roi, on: (row) => row.settled },
  won: { name: 'Andel vunna', value: (row) => share(row.won, row.settled), on: (row) => row.settled },
  bets: { name: 'Antal rättade spel', value: (row) => row.settled },
  unibet: { name: 'Resultat hos Unibet', value: (row) => row.books.unibet.profit },
  bet365: { name: 'Resultat hos bet365', value: (row) => row.books.bet365.profit },
} satisfies Record<string, Sort>;
export type LeaderSort = keyof typeof leaderSorts;
export const isLeaderSort = (value: string | null): value is LeaderSort => value !== null && Object.hasOwn(leaderSorts, value);

/** The models in the chosen order, and apart from them those with too few bets to be compared. Models without a figure come last whichever way it is sorted. */
export function sortLeaders(models: LeaderboardModel[], sort: LeaderSort, rising: boolean): { ranked: LeaderboardModel[]; few: LeaderboardModel[] } {
  const { value, on }: Sort = leaderSorts[sort];
  const sorted = [...models].sort((a, b) => {
    const [one, two] = [value(a), value(b)];
    if (one === null || two === null) return Number(one === null) - Number(two === null);
    return rising ? one - two : two - one;
  });
  const enough = (row: LeaderboardModel) => !on || on(row) >= FEW;
  return { ranked: sorted.filter(enough), few: sorted.filter((row) => !enough(row)) };
}

import { QueryCache, QueryClient } from '@tanstack/react-query';

/** Answers the edge cache gave while it was fetching newer numbers. Kept by object, so the answers themselves stay as they are. */
const old = new WeakSet<object>();
const WAITS = [4_000, 25_000];
const FORGET = 300_000;

export function noteAge(response: Response, answer: unknown): void {
  if (response.headers.get('x-vercel-cache') === 'STALE' && typeof answer === 'object' && answer !== null) old.add(answer);
}

/** Shows an older answer at once and asks again when the newer one should be ready: after 4 seconds, and once more after 25 if it was not. */
export function createQueryClient(): QueryClient {
  const asked = new Map<string, { times: number; at: number }>();
  const client: QueryClient = new QueryClient({
    defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: true } },
    queryCache: new QueryCache({
      onSuccess: (answer, query) => {
        if (typeof answer !== 'object' || answer === null || !old.has(answer)) {
          asked.delete(query.queryHash);
          return;
        }
        const now = Date.now();
        const before = asked.get(query.queryHash);
        const times = before && now - before.at < FORGET ? before.times : 0;
        const wait = WAITS[times];
        if (wait === undefined) return;
        asked.set(query.queryHash, { times: times + 1, at: now });
        setTimeout(() => void client.invalidateQueries({ queryKey: query.queryKey, exact: true }), wait);
      },
    }),
  });
  return client;
}

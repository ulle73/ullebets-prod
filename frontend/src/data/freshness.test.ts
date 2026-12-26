import { QueryObserver } from '@tanstack/react-query';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fetchSchedule } from './api';
import { createQueryClient } from './freshness';

const reply = (bets: number, cache: string) => new Response(JSON.stringify({ matches: [], bets }), { headers: { 'x-vercel-cache': cache } });

describe('an answer that was already old', () => {
  beforeEach(() => { vi.useFakeTimers(); });
  afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

  const watch = (caches: string[]) => {
    let calls = 0;
    const fetchMock = vi.fn(() => Promise.resolve(reply(calls, caches[Math.min(calls++, caches.length - 1)]!)));
    vi.stubGlobal('fetch', fetchMock);
    const client = createQueryClient();
    const stop = new QueryObserver(client, { queryKey: ['schedule'], queryFn: () => fetchSchedule(), staleTime: 60_000 }).subscribe(() => undefined);
    return { fetchMock, client, stop };
  };

  it('is shown at once and replaced a few seconds later', async () => {
    const { fetchMock, client, stop } = watch(['STALE', 'HIT']);
    await vi.advanceTimersByTimeAsync(100);
    expect(client.getQueryData(['schedule'])).toMatchObject({ bets: 0 });
    await vi.advanceTimersByTimeAsync(5_000);
    expect(client.getQueryData(['schedule'])).toMatchObject({ bets: 1 });
    await vi.advanceTimersByTimeAsync(60_000);
    expect(fetchMock).toHaveBeenCalledTimes(2);
    stop();
  });

  it('is asked for again only twice when nothing newer comes', async () => {
    const { fetchMock, stop } = watch(['STALE']);
    await vi.advanceTimersByTimeAsync(200_000);
    expect(fetchMock).toHaveBeenCalledTimes(3);
    stop();
  });

  it('leaves a fresh answer alone', async () => {
    const { fetchMock, stop } = watch(['MISS']);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    stop();
  });
});

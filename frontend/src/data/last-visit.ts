import { useEffect, useState } from 'react';

/** When the visitor last saw the bets. Kept in the browser only, nothing is sent anywhere. */
const STORAGE_KEY = 'ullebets.last-visit.v1';
/** Coming back within half an hour is the same visit, or the marks would vanish at the first click. */
const SAME_VISIT = 30 * 60_000;
interface Visit { last: number; since: number | null; }

function read(): Visit | null {
  try {
    const saved: unknown = JSON.parse(window.localStorage.getItem(STORAGE_KEY) ?? 'null');
    if (typeof saved !== 'object' || saved === null) return null;
    const { last, since } = saved as Partial<Visit>;
    return typeof last === 'number' && Number.isFinite(last) ? { last, since: typeof since === 'number' ? since : null } : null;
  } catch { return null; }
}

/** The time after which a bet is new to the visitor, or null the first time. Counted from when the answer was made, since it can be some minutes old. */
export function useNewSince(generatedAt: string | undefined): number | null {
  const [before] = useState(read);
  const made = generatedAt === undefined ? NaN : Date.parse(generatedAt);
  const since = before === null || Number.isNaN(made) ? null : made - before.last > SAME_VISIT ? before.last : before.since;
  useEffect(() => {
    if (Number.isNaN(made)) return;
    // An older answer from a cache never moves the clock back.
    try { window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ last: Math.max(made, before?.last ?? 0), since })); } catch { /* Then nothing is marked. */ }
  }, [made, since, before]);
  return since;
}

export const isNew = (placedAt: string, since: number | null) => since !== null && Date.parse(placedAt) > since;

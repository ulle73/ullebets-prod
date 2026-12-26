const KEY = 'ullebets:reloaded';
const PAUSE = 60_000;

/** True at most once a minute, so that a file that is really gone does not reload the page for ever. */
export function mayReload(store: Pick<Storage, 'getItem' | 'setItem'>, now: number): boolean {
  try {
    if (now - Number(store.getItem(KEY) ?? 0) < PAUSE) return false;
    store.setItem(KEY, String(now));
    return true;
  } catch {
    return false;
  }
}

/** A tab left open while a new version is published asks for files that no longer exist. Fetch the new version instead. */
export function reloadOnNewVersion(): void {
  window.addEventListener('vite:preloadError', (event) => {
    if (!mayReload(window.sessionStorage, Date.now())) return;
    event.preventDefault();
    window.location.reload();
  });
}

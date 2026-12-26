import { useEffect } from 'react';

/** Names the browser tab after the page. */
export function PageTitle({ name }: { name: string }) {
  useEffect(() => { document.title = `${name} · Ullebets`; }, [name]);
  return null;
}

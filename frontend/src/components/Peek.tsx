import { useEffect, useLayoutEffect, useRef, useState, type FocusEvent, type PointerEvent, type ReactNode } from 'react';
import { createPortal } from 'react-dom';

const GAP = 8;
const EDGE = 10;

export interface PeekTrigger {
  onPointerEnter: (event: PointerEvent<HTMLElement>) => void;
  onPointerLeave: (event: PointerEvent<HTMLElement>) => void;
  onFocus: (event: FocusEvent<HTMLElement>) => void;
  onBlur: () => void;
  open: (anchor: HTMLElement) => void;
}

/** A small panel beside something you point at. Opens on hover and keyboard focus, and on tap where the trigger calls open. */
export function Peek({ label, content, children }: { label: string; content: ReactNode; children: (trigger: PeekTrigger) => ReactNode }) {
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const [place, setPlace] = useState<{ left: number; top: number; fontFamily: string } | null>(null);
  const panel = useRef<HTMLDivElement>(null);
  // What happens next, after a short wait. Moving on before then cancels it.
  const [next, setNext] = useState<{ to: HTMLElement | null; wait: number } | null>(null);
  const later = (to: HTMLElement | null, wait: number) => setNext({ to, wait });
  useEffect(() => {
    if (!next) return undefined;
    const timer = setTimeout(() => setAnchor(next.to), next.wait);
    return () => clearTimeout(timer);
  }, [next]);

  useLayoutEffect(() => {
    if (!anchor || !panel.current) return undefined;
    const box = panel.current;
    const move = () => {
      const from = anchor.getBoundingClientRect();
      const { width, height } = box.getBoundingClientRect();
      const below = from.bottom + GAP;
      const fits = below + height <= window.innerHeight - EDGE;
      const above = from.top - GAP - height;
      setPlace({
        // The panel sits outside the page it belongs to, so it borrows the font.
        fontFamily: getComputedStyle(anchor).fontFamily,
        left: Math.max(EDGE, Math.min(from.left + from.width / 2 - width / 2, document.documentElement.clientWidth - width - EDGE)),
        top: fits || above < EDGE ? Math.max(EDGE, Math.min(below, window.innerHeight - height - EDGE)) : above,
      });
    };
    move();
    // The panel grows when its odds arrive.
    const watcher = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(move);
    watcher?.observe(box);
    const close = (event: Event) => {
      if (event instanceof KeyboardEvent ? event.key === 'Escape' : !(event.target instanceof Node && (box.contains(event.target) || anchor.contains(event.target)))) setAnchor(null);
    };
    document.addEventListener('keydown', close);
    document.addEventListener('pointerdown', close);
    window.addEventListener('scroll', close, true);
    return () => {
      watcher?.disconnect();
      document.removeEventListener('keydown', close);
      document.removeEventListener('pointerdown', close);
      window.removeEventListener('scroll', close, true);
    };
  }, [anchor]);

  const mouse = (event: PointerEvent<HTMLElement>) => event.pointerType !== 'touch';
  return (
    <>
      {children({
        onPointerEnter: (event) => { if (mouse(event)) later(event.currentTarget, 90); },
        onPointerLeave: (event) => { if (mouse(event)) later(null, 140); },
        onFocus: (event) => { if (event.currentTarget.matches(':focus-visible')) later(event.currentTarget, 0); },
        onBlur: () => later(null, 140),
        open: (to) => later(to, 0),
      })}
      {anchor && createPortal(
        <div className="peek" role="dialog" aria-label={label} ref={panel} style={place ?? { left: 0, top: 0, visibility: 'hidden' }}
          onPointerEnter={() => setNext(null)} onPointerLeave={(event) => { if (mouse(event)) later(null, 140); }}>
          {content}
        </div>, document.body)}
    </>
  );
}

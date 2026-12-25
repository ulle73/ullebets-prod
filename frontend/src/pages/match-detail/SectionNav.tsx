import { useEffect, useState } from 'react';

export type Section = [id: string, label: string];

/** How far down the screen a section must reach to count as the one being read. */
const READING_LINE = 140;

/** Jump between the parts of a long page. Stays at the top of the screen and marks the part being read. */
export function SectionNav({ sections }: { sections: Section[] }) {
  const [active, setActive] = useState(sections[0]?.[0]);
  const ids = sections.map(([id]) => id).join(' ');

  useEffect(() => {
    let frame = 0;
    const read = () => {
      frame = 0;
      const above = ids.split(' ').filter((id) => (document.getElementById(id)?.getBoundingClientRect().top ?? Infinity) <= READING_LINE);
      setActive(above.at(-1) ?? ids.split(' ')[0]);
    };
    const onScroll = () => { frame ||= requestAnimationFrame(read); };
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', onScroll);
      cancelAnimationFrame(frame);
    };
  }, [ids]);

  const jump = (id: string) => {
    const section = document.getElementById(id);
    if (!section) return;
    section.tabIndex = -1;
    section.focus({ preventScroll: true });
    section.scrollIntoView();
    // Parts that were not drawn yet get their real height now, so aim once more.
    requestAnimationFrame(() => {
      section.scrollIntoView();
      requestAnimationFrame(() => setActive(id));
    });
  };

  return (
    <nav className="section-nav" aria-label="Hoppa på sidan">
      {sections.map(([id, label]) => <button type="button" key={id} aria-current={id === active ? 'true' : undefined} onClick={() => jump(id)}>{label}</button>)}
    </nav>
  );
}

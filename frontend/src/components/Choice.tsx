import { ChevronDown } from 'lucide-react';
import { useEffect, useRef, useState, useSyncExternalStore } from 'react';

export function Choice<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: [T, string][]; onChange: (value: T) => void }) {
  return (
    <div className="bet-choice" role="group" aria-label={label}>
      {options.map(([key, text]) => <button type="button" key={key} aria-pressed={key === value} onClick={() => onChange(key)}>{text}</button>)}
    </div>
  );
}

const NARROW = '(max-width:640px)';
const watch = (changed: () => void) => {
  const media = window.matchMedia?.(NARROW);
  media?.addEventListener('change', changed);
  return () => media?.removeEventListener('change', changed);
};
const useNarrow = () => useSyncExternalStore(watch, () => window.matchMedia?.(NARROW).matches ?? false);

/**
 * Many choices that are easier to find by what they are about. All of them are in sight, except on a phone once one has been chosen:
 * there they fold into one row, so that the page starts with what was asked for.
 */
export function GroupedChoice<T extends string>({ label, value, groups, onChange }: { label: string; value: T; groups: [string, [T, string][]][]; onChange: (value: T) => void }) {
  const folds = useNarrow() && value !== '';
  const [open, setOpen] = useState(false);
  const [picked, setPicked] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  // The pressed button is gone once the list has folded, so the focus goes to the row that replaced it.
  useEffect(() => { if (picked) toggle.current?.focus({ preventScroll: true }); }, [picked, value]);
  const pick = (key: T) => { setOpen(false); setPicked(true); onChange(key); };
  const [group, chosen] = groups.flatMap(([name, options]) => options.filter(([key]) => key === value).map(([, text]) => [name, text] as const))[0] ?? ['', ''];
  const list = (
    <div className="grouped-choice" role="group" aria-label={label}>
      {groups.map(([name, options]) => (
        <div key={name} role="group" aria-label={name}>
          <span aria-hidden="true">{name}</span>
          <div>{options.map(([key, text]) => <button type="button" key={key} aria-pressed={key === value} onClick={() => pick(key)}>{text}</button>)}</div>
        </div>
      ))}
    </div>
  );
  if (!folds) return list;
  return (
    <>
      <button type="button" ref={toggle} className="grouped-choice__toggle" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span>{group}</span><strong>{chosen}</strong><em>{open ? 'Stäng' : 'Byt statistik'}<ChevronDown size={16} aria-hidden="true" /></em>
      </button>
      {open && list}
    </>
  );
}

/** Buttons where there is room for them, a list on a phone, so that the filters do not push the content off the screen. */
export function ChoiceOrList<T extends string>(props: { label: string; value: T; options: [T, string][]; onChange: (value: T) => void }) {
  const narrow = useNarrow();
  if (!narrow) return <Choice {...props} />;
  const { label, value, options, onChange } = props;
  return (
    <label className="choice-list">{label}
      <select className="bet-select" value={value} onChange={(event) => onChange(event.target.value as T)}>{options.map(([key, text]) => <option key={key} value={key}>{text}</option>)}</select>
    </label>
  );
}

import { useSyncExternalStore } from 'react';

export function Choice<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: [T, string][]; onChange: (value: T) => void }) {
  return (
    <div className="bet-choice" role="group" aria-label={label}>
      {options.map(([key, text]) => <button type="button" key={key} aria-pressed={key === value} onClick={() => onChange(key)}>{text}</button>)}
    </div>
  );
}

/** Many choices that are easier to find by what they are about. All of them are always in sight. */
export function GroupedChoice<T extends string>({ label, value, groups, onChange }: { label: string; value: T; groups: [string, [T, string][]][]; onChange: (value: T) => void }) {
  return (
    <div className="grouped-choice" role="group" aria-label={label}>
      {groups.map(([name, options]) => (
        <div key={name} role="group" aria-label={name}>
          <span aria-hidden="true">{name}</span>
          <div>{options.map(([key, text]) => <button type="button" key={key} aria-pressed={key === value} onClick={() => onChange(key)}>{text}</button>)}</div>
        </div>
      ))}
    </div>
  );
}

const NARROW = '(max-width:640px)';
const watch = (changed: () => void) => {
  const media = window.matchMedia?.(NARROW);
  media?.addEventListener('change', changed);
  return () => media?.removeEventListener('change', changed);
};

/** Buttons where there is room for them, a list on a phone, so that the filters do not push the content off the screen. */
export function ChoiceOrList<T extends string>(props: { label: string; value: T; options: [T, string][]; onChange: (value: T) => void }) {
  const narrow = useSyncExternalStore(watch, () => window.matchMedia?.(NARROW).matches ?? false);
  if (!narrow) return <Choice {...props} />;
  const { label, value, options, onChange } = props;
  return (
    <label className="choice-list">{label}
      <select className="bet-select" value={value} onChange={(event) => onChange(event.target.value as T)}>{options.map(([key, text]) => <option key={key} value={key}>{text}</option>)}</select>
    </label>
  );
}

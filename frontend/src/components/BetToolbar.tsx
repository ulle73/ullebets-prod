import * as Dialog from '@radix-ui/react-dialog';
import { Check, ChevronDown, SlidersHorizontal, X } from 'lucide-react';
import { useRef, useState } from 'react';
import { betViews, type BetView } from './bet-views';

/** Which model the page is about. Opens every model with a line on what it does. */
export function ViewPicker({ value, onChange }: { value: BetView; onChange: (view: BetView) => void }) {
  const [open, setOpen] = useState(false);
  const chosen = useRef<HTMLButtonElement>(null);
  return (
    <Dialog.Root open={open} onOpenChange={setOpen} modal={false}>
      <Dialog.Trigger className="view-picker" aria-label={`Byt modell. Nu visas ${value.name}`}><strong>{value.name}</strong><ChevronDown size={18} aria-hidden="true" /></Dialog.Trigger>
      <Dialog.Content className="bet-panel bet-panel--views" aria-describedby={undefined} onOpenAutoFocus={(event) => { event.preventDefault(); chosen.current?.focus(); }}>
        <header><Dialog.Title>Välj modell</Dialog.Title><Dialog.Close aria-label="Stäng"><X size={18} aria-hidden="true" /></Dialog.Close></header>
        <div className="view-groups">
          {betViews.map(([group, views]) => (
            <section aria-label={group} key={group}>
              <h3>{group}</h3>
              {views.map((view) => (
                <button type="button" key={view.key} ref={view.key === value.key ? chosen : undefined} aria-pressed={view.key === value.key} aria-label={view.name} aria-describedby={`view-${view.key}`} onClick={() => { setOpen(false); onChange(view); }}>
                  <strong>{view.name}{view.key === value.key && <Check size={15} aria-hidden="true" />}</strong><span id={`view-${view.key}`}>{view.about}</span>
                </button>
              ))}
            </section>
          ))}
        </div>
      </Dialog.Content>
    </Dialog.Root>
  );
}

/** One question the filter asks. The first option is what the page shows when nothing is chosen. */
export interface BetFilter { key: string; label: string; note?: string | undefined; value: string; options: { value: string; text: string; bets?: number }[] }

export function FilterMenu({ filters, onChange, onClear }: { filters: BetFilter[]; onChange: (key: string, value: string) => void; onClear: () => void }) {
  const active = filters.filter((filter) => filter.value);
  return (
    <>
      {active.length > 0 && (
        <ul className="filter-chips" aria-label="Valda filter">
          {active.map((filter) => {
            const text = filter.options.find((option) => option.value === filter.value)?.text;
            return <li key={filter.key}><button type="button" aria-label={`Ta bort filtret ${text}`} onClick={() => onChange(filter.key, '')}>{text}<X size={14} aria-hidden="true" /></button></li>;
          })}
        </ul>
      )}
      <Dialog.Root modal={false}>
        <Dialog.Trigger className="filter-toggle"><SlidersHorizontal size={16} aria-hidden="true" />Filter</Dialog.Trigger>
        <Dialog.Content className="bet-panel bet-panel--filters" aria-describedby={undefined}>
          <header><Dialog.Title>Filter</Dialog.Title><Dialog.Close aria-label="Stäng"><X size={18} aria-hidden="true" /></Dialog.Close></header>
          {filters.map((filter) => (
            <div className="filter-field" role="group" aria-label={filter.label} key={filter.key}>
              <p>{filter.label}{filter.note && <span>{filter.note}</span>}</p>
              <div>{filter.options.map((option) => <button type="button" key={option.value} aria-pressed={option.value === filter.value} onClick={() => onChange(filter.key, option.value)}>{option.text}{option.bets !== undefined && <span> ({option.bets})</span>}</button>)}</div>
            </div>
          ))}
          <footer>
            {active.length > 0 && <button type="button" onClick={onClear}>Rensa</button>}
            <Dialog.Close className="is-main">Visa spelen</Dialog.Close>
          </footer>
        </Dialog.Content>
      </Dialog.Root>
    </>
  );
}

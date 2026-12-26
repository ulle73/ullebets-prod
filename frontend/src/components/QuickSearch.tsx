import * as Dialog from '@radix-ui/react-dialog';
import { Search, X } from 'lucide-react';
import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';
import { useNavigate } from 'react-router-dom';
import { useHabits, useSchedule } from '../data/queries';
import { when } from '../domain/count-bets';
import { quickSearch } from '../domain/quick-search';
import { EntityLink } from './EntityLink';
import { TeamCrest } from './TeamCrest';

const typing = (target: EventTarget | null) => target instanceof HTMLElement && (target.isContentEditable || /^(input|select|textarea)$/i.test(target.tagName));

function Group({ name, children }: { name: string; children: ReactNode }) {
  return <section aria-label={name}><h3>{name}</h3><ul>{children}</ul></section>;
}

function Results({ onDone }: { onDone: () => void }) {
  const [search, setSearch] = useState('');
  const [now] = useState(() => Date.now());
  const habits = useHabits();
  const schedule = useSchedule();
  const list = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();
  const hits = quickSearch(search, habits.data, schedule.data?.matches ?? [], now);
  const none = !hits.teams.length && !hits.matches.length && !hits.leagues.length;
  const waiting = habits.isLoading || schedule.isLoading;

  const move = (event: KeyboardEvent) => {
    const links = [...(list.current?.querySelectorAll('a') ?? [])];
    if (event.key === 'Enter' && event.target === field.current && links[0]) {
      event.preventDefault();
      const first = links[0].getAttribute('href');
      if (first) void navigate(first);
      onDone();
    }
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    event.preventDefault();
    const at = links.indexOf(document.activeElement as HTMLAnchorElement) + (event.key === 'ArrowDown' ? 1 : -1);
    if (at < 0) field.current?.focus();
    else links[Math.min(at, links.length - 1)]?.focus();
  };

  return (
    <div className="quick-search__body" onKeyDown={move}>
      <label className="match-search"><Search size={18} aria-hidden="true" /><input ref={field} type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Lag, match eller liga" aria-label="Lag, match eller liga" autoComplete="off" /></label>
      <div className="quick-search__hits" ref={list} onClick={(event) => { if ((event.target as HTMLElement).closest('a')) onDone(); }}>
        {hits.teams.length > 0 && <Group name="Lag">{hits.teams.map((team) => <li key={team.key}><EntityLink kind="team" id={team.key}><TeamCrest name={team.name} teamKey={team.key} /><strong>{team.name}</strong><span>{team.league}</span></EntityLink></li>)}</Group>}
        {hits.matches.length > 0 && <Group name="Kommande matcher">{hits.matches.map((match) => <li key={match.matchKey}><EntityLink kind="match" id={match.matchKey}><strong>{match.homeTeamName} – {match.awayTeamName}</strong><span>{when(match.startTime!)}</span></EntityLink></li>)}</Group>}
        {hits.leagues.length > 0 && <Group name="Ligor">{hits.leagues.map((league) => <li key={league.key}><EntityLink kind="league" id={league.key}><strong>{league.name}</strong></EntityLink></li>)}</Group>}
        {waiting ? <p role="status">Hämtar lagen …</p> : habits.isError ? <p role="status">Alla lag kunde inte hämtas. Lag med kommande matcher går att hitta.</p> : none && <p role="status">Ingen träff.</p>}
      </div>
    </div>
  );
}

/** Finds a team, a match or a league from any page. Opens with / or Ctrl+K as well. */
export function QuickSearch() {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const press = (event: globalThis.KeyboardEvent) => {
      const chosen = (event.key === '/' && !typing(event.target)) || (event.key.toLowerCase() === 'k' && (event.ctrlKey || event.metaKey));
      if (!chosen || event.defaultPrevented) return;
      event.preventDefault();
      setOpen(true);
    };
    window.addEventListener('keydown', press);
    return () => window.removeEventListener('keydown', press);
  }, []);
  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger asChild><button type="button" className="icon-button" aria-label="Sök lag, match eller liga"><Search size={20} aria-hidden="true" /></button></Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="drawer-overlay" />
        <Dialog.Content className="quick-search" aria-describedby={undefined}>
          <Dialog.Title className="sr-only">Sök</Dialog.Title>
          <Results onDone={() => setOpen(false)} />
          <Dialog.Close asChild><button type="button" className="icon-button quick-search__close" aria-label="Stäng sökningen"><X size={20} aria-hidden="true" /></button></Dialog.Close>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

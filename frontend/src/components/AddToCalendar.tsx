import { CalendarPlus } from 'lucide-react';
import { calendarFile } from '../domain/calendar';
import type { MatchSummary } from '../domain/types';

/** Hands the visitor's own calendar a file. Nothing is sent to us, so no address is needed. */
export function AddToCalendar({ matches, label, name }: { matches: MatchSummary[]; label: string; name: string }) {
  const save = () => {
    const url = URL.createObjectURL(new Blob([calendarFile(matches, Date.now(), window.location.origin)], { type: 'text/calendar;charset=utf-8' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = `${name}.ics`;
    link.click();
    // Some browsers read the file after the click.
    window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
  };
  return <button type="button" className="follow-team" onClick={save}><CalendarPlus size={16} aria-hidden="true" />{label}</button>;
}

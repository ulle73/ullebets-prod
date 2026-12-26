import type { MatchSummary } from './types';

type Match = Pick<MatchSummary, 'matchKey' | 'startTime' | 'homeTeamName' | 'awayTeamName' | 'leagueName'>;

const escape = (text: string) => text.replace(/[\\;,]/g, '\\$&').replace(/\r?\n/g, '\\n');
const stamp = (time: number) => new Date(time).toISOString().replace(/[-:]|\.\d+/g, '');

/** At most 75 bytes on a line, as the standard asks. The rest goes on lines that start with a space. */
function fold(line: string): string {
  const encoder = new TextEncoder();
  let folded = '';
  let used = 0;
  for (const letter of line) {
    const size = encoder.encode(letter).length;
    if (used + size > 75) { folded += '\r\n '; used = 1; }
    folded += letter;
    used += size;
  }
  return folded;
}

export const canRemind = (match: Pick<Match, 'startTime'> & { state: string }, now: number) => match.state === 'upcoming' && match.startTime !== null && Date.parse(match.startTime) > now;

/** A calendar file (RFC 5545) with a reminder one hour before each kickoff, when the lineups usually are known. */
export function calendarFile(matches: Match[], now: number, site: string): string {
  const events = matches.flatMap((match) => {
    if (!match.startTime) return [];
    const start = Date.parse(match.startTime);
    const name = `${match.homeTeamName ?? 'Okänt lag'}–${match.awayTeamName ?? 'Okänt lag'}`;
    const link = `${site}/matcher/match-${match.matchKey.replace(/^\D+/, '')}`;
    return [
      // The same match always has the same name, so a file fetched again can replace the old entry.
      'BEGIN:VEVENT', `UID:${match.matchKey.replace(':', '-')}@ullebets`, `DTSTAMP:${stamp(now)}`, `DTSTART:${stamp(start)}`, `DTEND:${stamp(start + 2 * 3_600_000)}`,
      `SUMMARY:${escape(name)}`, `DESCRIPTION:${escape(`${match.leagueName ?? 'Fotboll'}\nOdds, startelvor och statistik: ${link}`)}`, `URL:${link}`, 'TRANSP:TRANSPARENT',
      'BEGIN:VALARM', 'ACTION:DISPLAY', `DESCRIPTION:${escape(`${name} börjar om en timme`)}`, 'TRIGGER:-PT1H', 'END:VALARM', 'END:VEVENT',
    ];
  });
  return ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Ullebets//Matcher//SV', ...events, 'END:VCALENDAR', ''].map(fold).join('\r\n');
}

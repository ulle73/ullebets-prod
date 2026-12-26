import { expect, it } from 'vitest';
import { calendarFile, canRemind } from './calendar';

const now = Date.parse('2026-12-25T12:00:00Z');
const match = { matchKey: 'sofascore:16363742', startTime: '2026-12-26T15:00:00+00:00', homeTeamName: 'Göteborg, Örgryte; & Åtvidabergs långa fotbollsförening', awayTeamName: 'Brighton & Hove Albion', leagueName: 'Premier League' };

it('writes a file that calendars can read', () => {
  const file = calendarFile([match, { ...match, matchKey: 'sofascore:2', startTime: null }], now, 'https://sidan.se');
  const lines = file.split('\r\n');
  expect(lines.every((line) => new TextEncoder().encode(line).length <= 75)).toBe(true);
  expect(file.replaceAll('\r\n', '')).not.toMatch(/[\r\n]/);
  const whole = file.replaceAll('\r\n ', '').split('\r\n');
  expect(whole).toEqual(expect.arrayContaining([
    'UID:sofascore-16363742@ullebets', 'DTSTAMP:20261225T120000Z', 'DTSTART:20261226T150000Z', 'DTEND:20261226T170000Z', 'TRIGGER:-PT1H',
    'SUMMARY:Göteborg\\, Örgryte\\; & Åtvidabergs långa fotbollsförening–Brighton & Hove Albion',
    'DESCRIPTION:Premier League\\nOdds\\, startelvor och statistik: https://sidan.se/matcher/match-16363742',
  ]));
  expect(whole.filter((line) => line === 'BEGIN:VEVENT')).toHaveLength(1);
  expect([whole[0], whole.at(-2), whole.at(-1)]).toEqual(['BEGIN:VCALENDAR', 'END:VCALENDAR', '']);
});

it('offers a reminder only before kickoff', () => {
  const row = { startTime: match.startTime, state: 'upcoming' };
  expect([canRemind(row, now), canRemind(row, now + 48 * 3_600_000), canRemind({ ...row, state: 'postponed' }, now), canRemind({ ...row, startTime: null }, now)]).toEqual([true, false, false, false]);
});

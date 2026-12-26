import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import { zoneRows, type PlacedShot } from '../domain/team-shots';
import { TeamShotMap } from './TeamShotMap';

const from = (count: number, y: number, x = 10, kind = 'miss'): PlacedShot[] => Array.from({ length: count }, () => ({ x, y, kind, xg: 0.1 }));
const own = [...from(50, 20), ...from(40, 50), ...from(10, 80, 30, 'goal')];

it('delar upp skotten på sida och avstånd och säger bara till om tydliga skillnader', () => {
  const rows = zoneRows(own, 'premier-league', false);
  expect(rows.map((row) => [row.zone, row.share, row.stands])).toEqual([['left', 0.5, true], ['middle', 0.4, true], ['right', 0.1, true], ['far', 0.1, true]]);
  expect(zoneRows([...from(25, 20), ...from(55, 50), ...from(20, 80, 30)], 'premier-league', false).some((row) => row.stands)).toBe(false);
  expect(zoneRows(own, 'eredivisie', false).every((row) => row.usual === null && !row.stands)).toBe(true);
  expect(zoneRows([], 'serie-a', false)).toEqual([]);
});

it('visar inte vilken sida laget släpper till på som en siffra', async () => {
  render(<TeamShotMap data={{ matches: 10, own, against: from(30, 50) }} league="premier-league" name="Laget" />);
  expect(screen.getByRole('img', { name: 'Skott av Laget: 100 skott och 10 mål på 10 matcher' })).toBeInTheDocument();
  expect(screen.getByRole('row', { name: /Från vänster\s*Mer än vanligt 50\s% 22\s%/ })).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Skott emot' }));
  expect(screen.queryByRole('row', { name: /Från vänster/ })).not.toBeInTheDocument();
  expect(screen.getByRole('row', { name: /Minst 22 m ut/ })).toBeInTheDocument();
});

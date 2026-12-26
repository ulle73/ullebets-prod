/**
 * What Unibet keeps of 100 kr staked, on average, per kind of bet, if the odds mirror the real chances.
 * Measured 2026-12-26 with scripts/offline_v2/measure_unibet_margins.py: last stored odds before kickoff, 174 matches in seven leagues,
 * up to 25 a league. Over and under: the line with the most even odds. Run the script again to refresh the numbers.
 */
export interface UnibetFee { name: string; keeps: number; note?: string; }

export const UNIBET_FEES: UnibetFee[] = [
  { name: '1X2', keeps: 3.8, note: '2–3 kr i de fem stora Europaligorna, 7–8 kr i Brasilien och Australien' },
  { name: 'Antal mål', keeps: 5.5 },
  { name: 'Båda lagen gör mål', keeps: 7.0 },
  { name: 'Ett lags mål', keeps: 7.7 },
  { name: 'Hörnor i matchen', keeps: 8.0 },
  { name: 'Ett lags hörnor', keeps: 8.3 },
  { name: 'Antal kort', keeps: 8.7 },
  { name: 'Ställningen i halvtid', keeps: 9.1 },
  { name: 'Hörnor i en halvlek', keeps: 9.9 },
  { name: 'Handikapp med tre val', keeps: 11.1 },
  { name: 'Flest hörnor', keeps: 12.4 },
  { name: 'Flest hörnor i en halvlek', keeps: 15.2 },
  { name: 'Flest kort', keeps: 15.3 },
  { name: 'Flest skott på mål', keeps: 15.7 },
];

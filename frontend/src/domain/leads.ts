/**
 * How matches ended from each score and minute: home win, draw, away win. Measured 2026-12-26 with scripts/offline_v2/measure_leads.py
 * on 1,486 played matches in seven leagues, all teams together. Run the script again to refresh the numbers.
 */
export type LeadMinute = '15' | '30' | '45' | '60' | '75';
export type Lead = 2 | 1 | 0 | -1 | -2;
export type Endings = [home: number, draw: number, away: number];

export const LEADS: Lead[] = [2, 1, 0, -1, -2];
export const LEAD_NAMES: Record<Lead, string> = {
  2: 'Hemmalaget leder med två eller fler', 1: 'Hemmalaget leder med ett', 0: 'Lika', '-1': 'Bortalaget leder med ett', '-2': 'Bortalaget leder med två eller fler',
};
/** Below this a share moves too much from match to match to be shown. */
export const FEWEST = 80;

export const ENDINGS: Record<LeadMinute, Record<Lead, Endings>> = {
  15: { 2: [25, 1, 0], 1: [158, 34, 35], 0: [475, 275, 299], '-1': [29, 34, 105], '-2': [2, 2, 12] },
  30: { 2: [78, 2, 1], 1: [246, 51, 41], 0: [320, 228, 230], '-1': [44, 60, 136], '-2': [1, 5, 43] },
  45: { 2: [160, 9, 1], 1: [269, 55, 36], 0: [227, 201, 166], '-1': [32, 73, 162], '-2': [1, 8, 86] },
  60: { 2: [251, 6, 3], 1: [232, 63, 20], 0: [177, 206, 112], '-1': [28, 59, 187], '-2': [1, 12, 129] },
  75: { 2: [304, 3, 0], 1: [271, 52, 11], 0: [100, 225, 81], '-1': [14, 59, 197], '-2': [0, 7, 162] },
};

export const matchesIn = (endings: Endings) => endings[0] + endings[1] + endings[2];

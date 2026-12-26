/**
 * How matches ended from each score and minute: home win, draw, away win. Measured 2026-12-26 with scripts/offline_v2/measure_leads.py
 * on 1,486 played matches in seven leagues, all teams together. Run the script again to refresh the numbers.
 */
export type LeadMinute = '15' | '30' | '45' | '60' | '75';
export type Lead = 2 | 1 | 0 | -1 | -2;
export type Endings = [home: number, draw: number, away: number];

export const LEAD_MINUTES: LeadMinute[] = ['15', '30', '45', '60', '75'];
/** The address of the next goal table at the measured minute closest to this one. */
export const nextGoalPath = (minute: number) =>
  `/statistik?visa=ledningar&fraga=nasta&minut=${LEAD_MINUTES.reduce((best, now) => (Math.abs(Number(now) - minute) < Math.abs(Number(best) - minute) ? now : best))}`;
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

/**
 * Who scored next from the same scores and minutes: home team, no more goal, away team. Measured 2026-12-26 on the same matches with
 * scripts/offline_v2/measure_next_goal.py, where the shares also had to be the same before and after 15 September.
 */
export const NEXT_GOAL: Record<LeadMinute, Record<Lead, Endings>> = {
  15: { 2: [15, 0, 11], 1: [117, 15, 95], 0: [533, 96, 420], '-1': [72, 15, 81], '-2': [9, 4, 3] },
  30: { 2: [45, 8, 28], 1: [177, 35, 126], 0: [366, 99, 313], '-1': [120, 28, 92], '-2': [20, 8, 21] },
  45: { 2: [86, 34, 50], 1: [170, 69, 121], 0: [258, 116, 220], '-1': [117, 54, 96], '-2': [33, 21, 41] },
  60: { 2: [98, 89, 73], 1: [122, 96, 97], 0: [196, 152, 147], '-1': [102, 92, 80], '-2': [49, 36, 57] },
  75: { 2: [81, 160, 66], 1: [94, 167, 73], 0: [105, 205, 96], '-1': [74, 133, 63], '-2': [38, 71, 60] },
};

export const matchesIn = (endings: Endings) => endings[0] + endings[1] + endings[2];

/**
 * What is left of an average match at each minute, both teams together. Measured 2026-12-26 with scripts/offline_v2/measure_remaining.py
 * on about 1,490 matches in seven leagues. The share that is left differs by at most 2 points between matches before and after 15 September.
 * Corners, fouls and throw-ins are only known per half, there on 1,900 matches in all nine leagues.
 */
export const LEFT: { name: string; total: number; left: Partial<Record<LeadMinute, number>> }[] = [
  { name: 'Mål', total: 2.88, left: { 15: 2.51, 30: 2.13, 45: 1.62, 60: 1.16, 75: 0.7 } },
  { name: 'Skott', total: 27.66, left: { 15: 24.18, 30: 20.22, 45: 15.08, 60: 10.63, 75: 6.25 } },
  { name: 'Skott på mål', total: 9.3, left: { 15: 8.13, 30: 6.8, 45: 5.1, 60: 3.57, 75: 2.12 } },
  { name: 'Gula kort', total: 4.01, left: { 15: 3.81, 30: 3.44, 45: 2.68, 60: 2.12, 75: 1.4 } },
  { name: 'Hörnor', total: 10.02, left: { 45: 5.37 } },
  { name: 'Frisparkar', total: 23.55, left: { 45: 12.43 } },
  { name: 'Inkast', total: 37.39, left: { 45: 18.64 } },
];

/**
 * The ten minutes after a team has taken so many shots in ten minutes, beside what the minute, the score and the teams' strength say.
 * Measured 2026-12-26 with scripts/offline_v2/test_pressure_spells.py on 558 matches from 15 September 2026 without a red card, at minute 15, 25,
 * 35, 55, 65 and 75. `scored`: percent of the times the team scored. The spell made neither forecast better (z -0.97 and +1.21, 3 was needed).
 */
export const AFTER_SPELL = [
  { shots: 'Inget skott', times: 1900, scored: 14.2, scoredExpected: 14.7, next: 1.39, nextExpected: 1.44 },
  { shots: '1 skott', times: 2074, scored: 13.8, scoredExpected: 15.5, next: 1.48, nextExpected: 1.49 },
  { shots: '2 skott', times: 1414, scored: 15.6, scoredExpected: 16.2, next: 1.67, nextExpected: 1.53 },
  { shots: '3 skott eller fler', times: 1308, scored: 17.0, scoredExpected: 17.3, next: 1.78, nextExpected: 1.6 },
];

/**
 * Shots in the 15 minutes before and after a team changed two players or more at once, from the break to minute 75, beside what the minute, the score,
 * the teams' strength and the shots so far say. Measured 2026-12-26 with scripts/offline_v2/measure_substitutions.py: 1,140 changes in 866 matches.
 * After: own shots x1.08 (z 3.7), shots against x0.93 (z -3.3), both in the matches before and after 15 September. Goals x1.02 and x1.00.
 */
export const DOUBLE_CHANGE = [
  { name: 'Egna skott', before: 2.11, beforeExpected: 2.47, after: 2.41, afterExpected: 2.23 },
  { name: 'Skott emot', before: 2.75, beforeExpected: 2.35, after: 2.12, afterExpected: 2.28 },
];

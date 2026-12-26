/**
 * Why players get their yellow cards. Measured 2026-12-26 with scripts/offline_v2/test_card_reasons.py on 1,212 matches without a red card and 4,629
 * yellow cards. Cards to coaches are left out. behind, level and ahead: cards against what the same team would get in the same minutes.
 * null: no difference that passed the limits set before the test.
 */
export interface CardReason { name: string; text: string; share: number; behind: number | null; level: number | null; ahead: number | null }

export const CARD_REASONS: CardReason[] = [
  { name: 'Fouls', text: 'och hands, filmning', share: 0.77, behind: null, level: null, ahead: null },
  { name: 'Protester', text: 'och bråk', share: 0.168, behind: 0.25, level: null, ahead: -0.34 },
  { name: 'Maskning', text: 'fördröjer spelet', share: 0.0445, behind: -0.96, level: null, ahead: 1.08 },
];

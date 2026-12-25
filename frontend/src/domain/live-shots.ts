/**
 * Shots left in a match from the clock, the score and the shots so far.
 * Numbers and check: scripts/offline_v2/test_live_shots.py. On 305 matches that were not used to set them, the rule beat
 * the forecast from before kickoff (z 4.0) and its chances were at most 2.4 points off. Shots on goal did not pass.
 */
const SHARE_LEFT = [1, 0.966, 0.92, 0.875, 0.83, 0.783, 0.735, 0.684, 0.636, 0.549, 0.499, 0.442, 0.388, 0.334, 0.282, 0.231, 0.175, 0.121];
/** By goals up or down, two or more counted as two. */
const PACE: Record<number, number> = { [-2]: 1.167, [-1]: 1.227, 0: 1.02, 1: 0.867, 2: 0.799 };
const TRUST = 20;
const SPREAD = 1.557;
export const LAST_MINUTE = (SHARE_LEFT.length - 1) * 5;

export function shotsLeft({ before, minute, lead, soFar }: { before: number; minute: number; lead: number; soFar: number }): number {
  const step = Math.min(minute / 5, SHARE_LEFT.length - 1);
  const low = Math.floor(step);
  const left = SHARE_LEFT[low]! + (step - low) * ((SHARE_LEFT[low + 1] ?? SHARE_LEFT[low]!) - SHARE_LEFT[low]!);
  const learned = before * left * ((TRUST + soFar) / (TRUST + before * (1 - left)));
  return learned * PACE[Math.max(-2, Math.min(2, lead))]!;
}

/** Chance that the final count passes the line, negative binomial for what is left. */
export function chanceOver(left: number, soFar: number, line: number): number {
  const most = Math.floor(line) - soFar;
  if (most < 0) return 1;
  const size = left / (SPREAD - 1);
  let chance = (1 / SPREAD) ** size;
  let total = 0;
  for (let k = 0; k <= most; k += 1) {
    total += chance;
    chance *= ((size + k) / (k + 1)) * (1 - 1 / SPREAD);
  }
  return Math.max(0, 1 - total);
}

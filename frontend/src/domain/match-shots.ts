export interface MatchEvent { home: boolean; minute: number; added: number | null; player: string | null; }
/** x: metres of a hundred from the goal line that is shot at. y: across, 50 in front of the goal, high to the right of the one who shoots. */
export interface MatchShot extends MatchEvent { kind: string; situation: string | null; head: boolean; x: number; y: number; xg: number | null; }
export interface MatchShots { shots: MatchShot[]; redCards: MatchEvent[]; }

export const isGoal = (shot: MatchShot) => shot.kind === 'goal' || shot.kind === 'own';
/** Cleared off the line counts as on target, as in the official statistics that bets are settled on. */
export const isOnTarget = (shot: MatchShot) => ['goal', 'save', 'blocked-off-line'].includes(shot.kind);
/** Same box as in the team profiles (habits.py). */
const inBox = (shot: MatchShot) => shot.x <= 15.8 && shot.y >= 21 && shot.y <= 79;

const KINDS: Record<string, string> = { goal: 'mål', own: 'självmål', save: 'räddat', miss: 'utanför', block: 'täckt', post: 'i ramen', 'blocked-off-line': 'räddat på mållinjen' };
const SITUATIONS: Record<string, string> = { penalty: 'straff', 'free-kick': 'frispark', corner: 'efter hörna' };

export const shotMinute = (event: MatchEvent) => `${event.minute}${event.added ? `+${event.added}` : ''}′`;
export const xgText = (value: number, digits = 2) => value.toLocaleString('sv-SE', { minimumFractionDigits: digits, maximumFractionDigits: digits });
/** What became of it, and how it came about when that matters. */
export const shotOutcome = (shot: MatchShot) => [KINDS[shot.kind] ?? 'skott', ...(shot.kind === 'own' ? [] : [SITUATIONS[shot.situation ?? ''], shot.head ? 'nick' : undefined])].filter(Boolean).join(', ');

export interface ShotSide { shots: number; onTarget: number; inBox: number; xg: number; }

/** Numbers of one team. An own goal is a goal but not a shot. */
export function shotSide(shots: MatchShot[], home: boolean): ShotSide {
  const own = shots.filter((shot) => shot.home === home && shot.kind !== 'own');
  return { shots: own.length, onTarget: own.filter(isOnTarget).length, inBox: own.filter(inBox).length, xg: own.reduce((sum, shot) => sum + (shot.xg ?? 0), 0) };
}

/** Some leagues have shots without xG. */
export function hasXg(shots: MatchShot[]): boolean {
  const own = shots.filter((shot) => shot.kind !== 'own');
  return own.length > 0 && own.filter((shot) => shot.xg !== null).length >= 0.9 * own.length;
}

export const biggest = (shots: MatchShot[], most: number) => shots.filter((shot) => shot.xg !== null).sort((a, b) => b.xg! - a.xg!).slice(0, most);

/** Added time of the first half stands on minute 45, or it would lie on top of the second half. */
export const clock = (event: MatchEvent) => event.minute + (event.minute >= 90 ? event.added ?? 0 : 0);

/** xG gathered so far, one step for each shot. */
export function gathered(shots: MatchShot[], home: boolean): { minute: number; total: number; shot: MatchShot }[] {
  let total = 0;
  return shots.filter((shot) => shot.home === home).map((shot) => ({ minute: clock(shot), total: (total += shot.xg ?? 0), shot }));
}

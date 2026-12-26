export interface PlacedShot { x: number; y: number; kind: string; xg: number | null; }
export interface TeamShots { matches: number; own: PlacedShot[]; against: PlacedShot[]; }

export type Zone = 'left' | 'middle' | 'right' | 'far';
/** Same limits as in scripts/offline_v2/test_shot_places.py. High y is to the right of the one who shoots. */
const ZONES: Record<Zone, (shot: PlacedShot) => boolean> = {
  left: (shot) => shot.y < 40, middle: (shot) => shot.y >= 40 && shot.y <= 60, right: (shot) => shot.y > 60, far: (shot) => shot.x * 1.05 >= 22,
};
export const ZONE_NAMES: Record<Zone, string> = { left: 'Från vänster', middle: 'Från mitten', right: 'Från höger', far: 'Minst 22 m ut' };

/** Left, right and far of all shots without penalties until December 2026. The two added leagues have too few shot maps. */
const USUAL: Record<string, [left: number, right: number, far: number]> = {
  'brasileirao-serie-a': [.253, .228, .286], 'a-league-men': [.229, .222, .236], bundesliga: [.216, .206, .198], 'ligue-1': [.229, .216, .22],
  'la-liga': [.249, .225, .248], 'premier-league': [.217, .225, .205], 'serie-a': [.225, .221, .231],
};

export interface ZoneRow { zone: Zone; share: number; usual: number | null; /** Further from the usual than chance alone often gives. */ stands: boolean; }

/** The side a team gives away shots from did not repeat in the test, so only the distance is compared there. */
export function zoneRows(shots: PlacedShot[], league: string | null | undefined, against: boolean): ZoneRow[] {
  const usual = USUAL[league ?? ''];
  if (!shots.length) return [];
  return (against ? ['far'] satisfies Zone[] : ['left', 'middle', 'right', 'far'] satisfies Zone[]).map((zone) => {
    const share = shots.filter(ZONES[zone]).length / shots.length;
    const level = usual ? { left: usual[0], middle: 1 - usual[0] - usual[1], right: usual[1], far: usual[2] }[zone] : null;
    return { zone, share, usual: level, stands: level !== null && Math.abs(share - level) >= 2.5 * Math.sqrt((level * (1 - level)) / shots.length) };
  });
}

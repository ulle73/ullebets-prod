import { useState } from 'react';
import { Link } from 'react-router-dom';
import { count } from '../../domain/count-bets';
import { Choice } from '../Choice';
import { fairOdds, firstQuarter, hasNoShots, lacksShotData, roughOdds, share, type Shooter, type TeamHabits } from '../../domain/habits';

export type ShooterView = 'shot' | 'onTarget';
export interface ShooterRow { shooter: Shooter; teamName?: string | null; teamKey?: string; note?: string; to?: string; /** Will not play, so no chance is shown. */ out?: boolean; }
export const POSITIONS: Record<string, string> = { F: 'anfallare', M: 'mittfältare', D: 'försvarare', G: 'målvakt' };

/** How often the player cleared the line: over 0.5 needs one, over 1.5 needs two. */
const cleared = (shooter: Shooter, view: ShooterView, line: number, matches = Infinity) => (view === 'onTarget' ? shooter.lastOnTarget : shooter.last).slice(-matches).filter((value) => value > line).length;

/** By chance on over 0.5. The higher lines have no tested chance, so there the hits decide. */
export function sortShooters<T extends { shooter: Shooter; out?: boolean }>(rows: T[], view: ShooterView, line: number): T[] {
  const chance = ({ shooter }: T) => (view === 'onTarget' ? shooter.nextOnTarget : shooter.nextShot);
  const hits = ({ shooter }: T, over: number) => cleared(shooter, view, over);
  return [...rows].sort((a, b) => Number(a.out ?? false) - Number(b.out ?? false) || (line > 0.5 ? hits(b, line) - hits(a, line) : 0)
    || (chance(b) ?? -1) - (chance(a) ?? -1) || hits(b, 0.5) / b.shooter.matches - hits(a, 0.5) / a.shooter.matches);
}

export function ShooterChoice({ view, onView, line, onLine }: { view: ShooterView; onView: (view: ShooterView) => void; line: number; onLine: (line: number) => void }) {
  return (
    <div className="shooter-choice">
      <Choice label="Skott eller skott på mål" value={view} onChange={onView} options={[['shot', 'Skott'], ['onTarget', 'På mål']]} />
      <Choice label="Lina" value={String(line)} onChange={(value) => onLine(Number(value))} options={[['0.5', 'Över 0,5'], ['1.5', 'Över 1,5'], ['2.5', 'Över 2,5']]} />
    </div>
  );
}

export function useShooterChoice() {
  const [view, onView] = useState<ShooterView>('shot');
  const [line, onLine] = useState(0.5);
  return { view, onView, line, onLine };
}

/** What happened, not what will: how often a player comes on or goes off did not hold as a forecast. The last minutes are left out, for they cost few shots. */
const OFTEN = { on: 4, off: 5, late: 85 };
export function playingTime({ cameOn = [], wentOff = [], changesKnown = 0 }: Shooter): string | null {
  const on = cameOn.filter(Boolean).length;
  const off = wentOff.filter((minute) => minute > 0 && minute < OFTEN.late).length;
  if (on >= OFTEN.on) return `inhoppare i ${on} av ${changesKnown}`;
  return off >= OFTEN.off ? `utbytt i ${off} av ${changesKnown}` : null;
}

const change = (on = 0, off = 0) => `${on ? `, kom in i minut ${on}` : ''}${off ? `, byttes ut i minut ${off}` : ''}`;

function LastTen({ values, line, shooter }: { values: number[]; line: number; shooter: Shooter }) {
  const texts = values.map((value, index) => `${value}${change(shooter.cameOn?.[index], shooter.wentOff?.[index])}`);
  return (
    <span className="last-ten" role="img" aria-label={`Senaste matcherna, äldst först: ${texts.join('; ')}`}>
      {values.map((value, index) => <i key={index} className={`${value > line ? '' : value ? 'is-short' : 'is-zero'}${shooter.cameOn?.[index] ? ' is-sub' : ''}`.trim() || undefined} style={{ height: `${value ? Math.min(value, 6) * 4 + 3 : 2}px` }} title={texts[index]} />)}
    </span>
  );
}

export function ShooterTable({ rows, view, line, title, tone, most }: { most?: number | undefined; rows: ShooterRow[]; view: ShooterView; line: number; title?: string; tone?: 'home' | 'away' }) {
  const target = view === 'onTarget';
  const over = `Över ${line.toLocaleString('sv-SE')}`;
  return (
    <div className={`bet-table bet-table--stack shooter-table${tone === 'away' ? ' shooter-table--away' : ''}`}>
      {title && <h3 className={tone && `team-dot team-dot--${tone}`}>{title}</h3>}
      <table>
        <thead><tr><th scope="col">Spelare</th><th scope="col">Senaste matcherna</th><th scope="col">Per match</th><th scope="col">{over}</th>{line < 1 ? <><th scope="col">Chans nästa match</th><th scope="col">Vårt odds</th>{target && <th scope="col">Första kvarten</th>}</> : <th scope="col">Senaste 5</th>}</tr></thead>
        <tbody>
          {sortShooters(rows, view, line).slice(0, most).map((row) => {
            const { shooter, teamName, teamKey, note, to, out } = row;
            const chance = target ? shooter.nextOnTarget : shooter.nextShot;
            const time = playingTime(shooter);
            return (
              <tr key={`${teamKey ?? ''}:${shooter.playerId}`} className={out ? 'is-out' : undefined}>
                <th scope="row">{shooter.name}<span>{teamKey ? <Link to={`/lag/${encodeURIComponent(teamKey)}`}>{teamName}</Link> : POSITIONS[shooter.position ?? ''] ?? ''}{note && (to ? <> · <Link to={to}>{note}</Link></> : ` · ${note}`)}{time && <em className="playing-time">{time}</em>}</span></th>
                <td className="shooter-table__last"><LastTen values={target ? shooter.lastOnTarget : shooter.last} line={line} shooter={shooter} /></td>
                <td data-label="Per match">{count((target ? shooter.onTarget : shooter.shots) / shooter.matches)}</td>
                <td data-label={over}>{cleared(shooter, view, line)} av {shooter.matches}</td>
                {line < 1
                  ? <><td data-label="Chans nästa"><strong>{out || chance === null ? '—' : share(chance)}</strong></td><td data-label="Vårt odds">{out || chance === null ? '—' : fairOdds(chance)}</td>
                    {target && <td className="shooter-table__early" data-label="På mål första kvarten">{out || chance === null ? '—' : <>{share(firstQuarter(chance))} <span>odds {roughOdds(firstQuarter(chance))}</span></>}</td>}</>
                  : <td data-label="Senaste 5">{cleared(shooter, view, line, 5)} av {Math.min(5, shooter.matches)}</td>}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/** Says when the numbers rest on older matches than they seem to. */
export function MissingShots({ teams, shooters = false }: { teams: { name: string; habits: TeamHabits }[]; shooters?: boolean }) {
  const old = teams.filter(({ habits }) => lacksShotData(habits));
  if (!old.length) return null;
  if (teams.every(({ habits }) => hasNoShots(habits))) {
    return <p className="missing-shots" role="status"><strong>Skottdata saknas.</strong> Vi har inte hämtat skotten från {teams.length > 2 ? 'den här ligans' : teams.length > 1 ? 'de här lagens' : 'lagets'} matcher än. {shooters ? 'Därför kan vi inte visa några skyttar.' : 'Därför saknas en del av siffrorna.'}</p>;
  }
  // Some of the teams only: the others have their numbers and chances as usual.
  const some = old.length < teams.length;
  return (
    <p className="missing-shots" role="status">
      <strong>Skottdata saknas.</strong>{' '}
      {teams.length > 2 ? `${old.length} av ${teams.length} lag saknar skottdata från flera av sina senaste matcher.`
        : old.map(({ name, habits }) => `${name}: ${habits.shotMaps!.of - habits.shotMaps!.have} av de senaste ${habits.shotMaps!.of} matcherna.`).join(' ')}{' '}
      {some ? 'Deras siffror' : 'Siffrorna'} {shooters ? `kommer från äldre matcher, så ${some ? 'för dem visar vi' : 'vi visar'} ingen chans.` : 'bygger därför mest på äldre matcher.'}
    </p>
  );
}

/** bench: a listed player is a substitute. Even those who came on had a shot less often than the chance says (test_playing_time.py). */
export function ShooterNote({ line, shooters, view = 'shot', bench = false }: { line: number; shooters: Shooter[]; view?: ShooterView; bench?: boolean }) {
  return (
    <p className="habit-note">
      Noll kan betyda att spelaren vilade eller var skadad.{shooters.some((shooter) => shooter.cameOn?.some(Boolean)) && ' En prick under stapeln betyder att spelaren hoppade in. Utbytt räknas före minut 85.'}{' '}
      {view === 'onTarget' && line < 1 && 'Första kvarten är chansen till skott på mål före 15:00, prövad på 704 matcher. '}
      {bench && line < 1 && <><strong>Räkna med lägre chans för den som sitter på bänken.</strong>{' '}</>}
      {line < 1
        ? <><strong>Högre odds hos Unibet än vårt är inget speltips.</strong> Vi testade det på höstens matcher och hittade ingen säker vinst. Spelarna klarade linan mer sällan än vi trodde, bland annat för att alla inte spelade. Kolla startelvan först.</>
        : <><strong>De höga linorna är dyra.</strong> Den som spelat på alla hos Unibet sedan i somras hade förlorat en stor del av insatserna.</>}
    </p>
  );
}

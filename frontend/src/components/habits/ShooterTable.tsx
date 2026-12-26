import { useState } from 'react';
import { Link } from 'react-router-dom';
import { count } from '../../domain/count-bets';
import { Choice } from '../Choice';
import { fairOdds, hasNoShots, lacksShotData, share, type Shooter, type TeamHabits } from '../../domain/habits';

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

function LastTen({ values, line }: { values: number[]; line: number }) {
  return (
    <span className="last-ten" role="img" aria-label={`Senaste matcherna, äldst först: ${values.join(', ')}`}>
      {values.map((value, index) => <i key={index} className={value > line ? undefined : value ? 'is-short' : 'is-zero'} style={{ height: `${value ? Math.min(value, 6) * 4 + 3 : 2}px` }} title={`${value}`} />)}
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
        <thead><tr><th scope="col">Spelare</th><th scope="col">Senaste matcherna</th><th scope="col">Per match</th><th scope="col">{over}</th>{line < 1 ? <><th scope="col">Chans nästa match</th><th scope="col">Vårt odds</th></> : <th scope="col">Senaste 5</th>}</tr></thead>
        <tbody>
          {sortShooters(rows, view, line).slice(0, most).map((row) => {
            const { shooter, teamName, teamKey, note, to, out } = row;
            const chance = target ? shooter.nextOnTarget : shooter.nextShot;
            return (
              <tr key={`${teamKey ?? ''}:${shooter.playerId}`} className={out ? 'is-out' : undefined}>
                <th scope="row">{shooter.name}<span>{teamKey ? <Link to={`/lag/${encodeURIComponent(teamKey)}`}>{teamName}</Link> : POSITIONS[shooter.position ?? ''] ?? ''}{note && (to ? <> · <Link to={to}>{note}</Link></> : ` · ${note}`)}</span></th>
                <td className="shooter-table__last"><LastTen values={target ? shooter.lastOnTarget : shooter.last} line={line} /></td>
                <td data-label="Per match">{count((target ? shooter.onTarget : shooter.shots) / shooter.matches)}</td>
                <td data-label={over}>{cleared(shooter, view, line)} av {shooter.matches}</td>
                {line < 1
                  ? <><td data-label="Chans nästa"><strong>{out || chance === null ? '—' : share(chance)}</strong></td><td data-label="Vårt odds">{out || chance === null ? '—' : fairOdds(chance)}</td></>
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
  return (
    <p className="missing-shots" role="status">
      <strong>Skottdata saknas.</strong>{' '}
      {teams.length > 2 ? `${old.length} av ${teams.length} lag saknar skottdata från flera av sina senaste matcher.`
        : old.map(({ name, habits }) => `${name}: ${habits.shotMaps!.of - habits.shotMaps!.have} av de senaste ${habits.shotMaps!.of} matcherna.`).join(' ')}{' '}
      {shooters ? 'Siffrorna kommer från äldre matcher, så vi visar ingen chans.' : 'Siffrorna bygger därför mest på äldre matcher.'}
    </p>
  );
}

export function ShooterNote({ line }: { line: number }) {
  return (
    <p className="habit-note">
      Noll kan betyda att spelaren vilade eller var skadad.{' '}
      {line < 1
        ? <><strong>Högre odds hos Unibet än vårt är inget speltips.</strong> Vi testade det på höstens matcher och hittade ingen säker vinst. Spelarna klarade linan mer sällan än vi trodde, bland annat för att alla inte spelade. Kolla startelvan först.</>
        : <><strong>De höga linorna är dyra.</strong> Den som spelat på alla hos Unibet sedan i somras hade förlorat en stor del av insatserna.</>}
    </p>
  );
}

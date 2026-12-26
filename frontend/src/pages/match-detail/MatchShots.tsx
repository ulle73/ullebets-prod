import { useState, type PointerEvent } from 'react';
import { biggest, clock, gathered, hasXg, isGoal, isOnTarget, shotMinute, shotOutcome, shotSide, xgText, type MatchShot, type MatchShots as Shots } from '../../domain/match-shots';

/** Metres: how far out from the goal the picture reaches, and across the pitch. */
const DEEP = 42;
const WIDE = 68;

/** The home team shoots at the goal on the left and the away team at the one on the right, each under its own name. */
function place(shot: MatchShot): [number, number] {
  const out = Math.min(DEEP - 2, (shot.x / 100) * 105);
  return shot.home ? [out, ((100 - shot.y) / 100) * WIDE] : [DEEP - out, (shot.y / 100) * WIDE];
}

const radius = (shot: MatchShot) => (shot.xg === null ? 1.3 : 0.8 + 2.6 * Math.sqrt(shot.xg));

function Half({ shots, home, name, picked, onPick }: { shots: MatchShot[]; home: boolean; name: string; picked: MatchShot | undefined; onPick: (shot: MatchShot) => void }) {
  const own = shots.filter((shot) => shot.home === home);
  const nearest = (event: PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const [x, y] = [((event.clientX - box.left) / box.width) * DEEP, ((event.clientY - box.top) / box.height) * WIDE];
    const found = own.map((shot) => { const [a, b] = place(shot); return { shot, away: Math.hypot(a - x, b - y) }; }).sort((a, b) => a.away - b.away)[0];
    if (found && found.away < 6) onPick(found.shot);
  };
  const goals = own.filter(isGoal).length;
  return (
    <figure className={`shot-half shot-half--${home ? 'home' : 'away'}`}>
      <figcaption className={`team-dot team-dot--${home ? 'home' : 'away'}`}>{name}</figcaption>
      <svg viewBox={`0 0 ${DEEP} ${WIDE}`} role="img" aria-label={`${name}: ${own.length} avslut, ${goals} mål`} onPointerDown={nearest} onPointerMove={(event) => { if (event.pointerType === 'mouse') nearest(event); }}>
        <g className="shot-half__lines" transform={home ? undefined : `translate(${DEEP} 0) scale(-1 1)`}>
          <path d="M42 .3H.3V67.7H42" /><path d="M.3 13.8H16.5V54.2H.3" /><path d="M.3 24.8H5.5V43.2H.3" /><path d="M16.5 26.7A9.15 9.15 0 0 1 16.5 41.3" />
          <path className="shot-half__goal" d="M.3 30.3V37.7" />
        </g>
        {/* Small ones last, so that a big one never hides them. */}
        {[...own].sort((a, b) => radius(b) - radius(a)).map((shot, index) => {
          const [x, y] = place(shot);
          return <circle key={index} cx={x} cy={y} r={radius(shot)} className={[isGoal(shot) ? 'is-goal' : isOnTarget(shot) ? 'is-target' : '', shot === picked ? 'is-picked' : ''].join(' ').trim() || undefined} />;
        })}
      </svg>
    </figure>
  );
}

function Race({ shots, names }: { shots: MatchShot[]; names: [string, string] }) {
  const end = Math.max(95, ...shots.map(clock));
  const lines = [true, false].map((home) => gathered(shots, home));
  const totals = lines.map((line) => line.at(-1)?.total ?? 0);
  const top = Math.max(1, ...totals) * 1.08;
  const at = (minute: number, total: number) => [(minute / end) * 100, 100 - (total / top) * 100] as const;
  const path = (line: ReturnType<typeof gathered>) => {
    const steps = line.map(({ minute, total }) => { const [x, y] = at(minute, total); return `H${x.toFixed(2)}V${y.toFixed(2)}`; });
    return `M0 100${steps.join('')}H100`;
  };
  return (
    <figure className="xg-race" aria-label={`Chanserna över tid. ${names[0]} ${xgText(totals[0]!)} xG, ${names[1]} ${xgText(totals[1]!)} xG.`}>
      <figcaption>När chanserna kom<span>{names.map((name, side) => <span key={name} className={`team-dot team-dot--${side ? 'away' : 'home'}`}>{name}</span>)}</span></figcaption>
      <div className="xg-race__plot" aria-hidden="true">
        <svg viewBox="0 0 100 100" preserveAspectRatio="none">
          {Array.from({ length: Math.floor(top) }, (_, step) => <path key={step} className="xg-race__grid" d={`M0 ${at(0, step + 1)[1]}H100`} />)}
          <path className="xg-race__grid" d={`M${at(45, 0)[0]} 0V100`} />
          <path className="is-away" d={path(lines[1]!)} /><path className="is-home" d={path(lines[0]!)} />
        </svg>
        {Array.from({ length: Math.floor(top) }, (_, step) => <small key={step} className="xg-race__level" style={{ top: `${at(0, step + 1)[1]}%` }}>{step + 1}</small>)}
        {lines.flatMap((line, side) => line.filter(({ shot }) => isGoal(shot)).map(({ minute, total }, index) => {
          const [left, y] = at(minute, total);
          return <i key={`${side} ${index}`} className={side ? 'is-away' : undefined} style={{ left: `${left}%`, top: `${y}%` }} />;
        }))}
      </div>
      <div className="xg-race__minutes" aria-hidden="true">{[0, 45, 90].map((minute) => <span key={minute} style={{ left: `${(minute / end) * 100}%` }}>{minute === 45 ? 'Paus' : minute}</span>)}</div>
    </figure>
  );
}

/** How a match that has been played went, shot by shot. */
export function MatchShots({ data, homeName, awayName }: { data: Shots; homeName: string; awayName: string }) {
  const { shots, redCards } = data;
  const valued = hasXg(shots);
  const best = valued ? biggest(shots, 5) : [];
  const [chosen, setChosen] = useState<MatchShot>();
  const [all, setAll] = useState(false);
  const listed = all ? shots : valued ? best : shots.filter(isGoal);
  const picked = chosen ?? best[0];
  const [home, away] = [shotSide(shots, true), shotSide(shots, false)];
  const rows: [string, string, string, number, number][] = [
    ...(valued ? [['xG', xgText(home.xg), xgText(away.xg), home.xg, away.xg]] satisfies [string, string, string, number, number][] : []),
    ['Skott', String(home.shots), String(away.shots), home.shots, away.shots],
    ['På mål', String(home.onTarget), String(away.onTarget), home.onTarget, away.onTarget],
    ['I straffområdet', String(home.inBox), String(away.inBox), home.inBox, away.inBox],
  ];
  const team = (isHome: boolean) => (isHome ? homeName : awayName);
  return (
    <section id="skotten" className="analytics-panel match-shots" aria-label="Så gick matchen">
      <header className="analytics-section-title"><h2>Så gick matchen</h2><span>Varje avslut</span></header>
      <div className="match-shots__grid">
        <div>
          <div className="match-shots__pitch">
            <Half shots={shots} home name={homeName} picked={picked} onPick={setChosen} />
            <Half shots={shots} home={false} name={awayName} picked={picked} onPick={setChosen} />
          </div>
          <p className="match-shots__picked" aria-live="polite">{picked
            ? <><strong>{shotMinute(picked)} {picked.player}</strong> {shotOutcome(picked)}{picked.xg !== null && `, xG ${xgText(picked.xg)}`}{!chosen && <span> Matchens största chans. Peka på en prick för att se en annan.</span>}</>
            : <span>Peka på en prick för att se skottet.</span>}</p>
          <p className="match-shots__key"><span><i className="is-goal" />Mål</span><span><i className="is-target" />På mål</span><span><i />Övriga</span>{valued && <span>Större prick är en bättre chans</span>}</p>
        </div>
        <div>
          <table className="match-shots__numbers">
            <thead className="sr-only"><tr><th scope="col">{homeName}</th><th scope="col">Vad</th><th scope="col">{awayName}</th></tr></thead>
            <tbody>{rows.map(([label, left, right, a, b]) => <tr key={label}><td className={a > b ? 'is-most' : undefined}>{left}</td><th scope="row">{label}</th><td className={b > a ? 'is-most' : undefined}>{right}</td></tr>)}</tbody>
          </table>
          {valued && <Race shots={shots} names={[homeName, awayName]} />}
          {redCards.length > 0 && <p className="match-shots__red">{redCards.map((card, index) => <span key={index}><i aria-hidden="true" />Rött kort {shotMinute(card)} {card.player}, {team(card.home)}</span>)}</p>}
        </div>
      </div>
      {listed.length > 0 && (
        <table className="match-shots__best">
          <caption>{all ? 'Alla avslut' : valued ? 'Största chanserna' : 'Målen'}</caption>
          <thead className="sr-only"><tr><th scope="col">Minut</th><th scope="col">Spelare</th>{valued && <th scope="col">xG</th>}</tr></thead>
          <tbody>{listed.map((shot, index) => (
            <tr key={index}><td>{shotMinute(shot)}</td><th scope="row" className={`team-dot team-dot--${shot.home ? 'home' : 'away'}`}>{shot.player}<span>{shot.kind === 'own' ? `Självmål av ${team(!shot.home)}` : `${team(shot.home)} · ${shotOutcome(shot)}`}</span></th>{valued && <td>{shot.xg === null ? '–' : xgText(shot.xg)}</td>}</tr>
          ))}</tbody>
        </table>
      )}
      <button type="button" className="builder-more" aria-expanded={all} onClick={() => setAll(!all)}>{all ? 'Visa färre' : `Visa alla ${shots.length} avslut`}</button>
      <p className="habit-note">{valued ? <>xG är hur många mål chanserna brukar ge. Laget med högst xG vinner 58{'\u00a0'}% av matcherna, så resultatet säger inte allt.</> : 'Den här ligan saknar xG, så alla prickar är lika stora.'}{shots.some((shot) => shot.kind === 'own') && ' Självmål räknas inte som skott.'}</p>
    </section>
  );
}

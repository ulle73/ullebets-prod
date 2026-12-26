import { useState } from 'react';
import { count } from '../../domain/count-bets';
import { countOver, hasLines, testedLines } from '../../domain/count-lines';
import { COUNT_NAMES, fairOdds, share, type CountStat, type ExpectedCount } from '../../domain/habits';
import { Choice } from '../Choice';

function TeamLine({ stat, name, tone, expected }: { stat: CountStat; name: string; tone: 'home' | 'away'; expected: number }) {
  const lines = testedLines(expected);
  const [line, setLine] = useState(Math.floor(expected) + 0.5);
  const over = countOver(stat, expected, line);
  return (
    <div>
      <h3><span className={`team-dot team-dot--${tone}`}>{name}</span></h3>
      <label className="count-lines__line">Lina
        <select className="bet-select" value={line} onChange={(event) => setLine(Number(event.target.value))}>{lines.map((value) => <option key={value} value={value}>{value.toLocaleString('sv-SE')}</option>)}</select>
      </label>
      <dl>
        <div><dt>Väntat</dt><dd>{count(expected)}</dd></div>
        <div><dt>Över</dt><dd>{share(over)}<small>rättvist odds {fairOdds(over)}</small></dd></div>
        <div><dt>Under</dt><dd>{share(1 - over)}<small>rättvist odds {fairOdds(1 - over)}</small></dd></div>
      </dl>
    </div>
  );
}

/** Pick a line and see the chance and the break-even odds, for the counts whose chances held in our test. */
export function CountLines({ rows, homeName, awayName }: { rows: ExpectedCount[]; homeName: string; awayName: string }) {
  const tested = rows.filter((row) => hasLines(row.stat));
  const [stat, setStat] = useState<CountStat | null>(null);
  const row = tested.find((one) => one.stat === stat) ?? tested[0];
  if (!row) return null;
  return (
    <div className="live-shots count-lines">
      <header><h3>Över eller under</h3>{tested.length > 1 && <Choice label="Vilken statistik" value={row.stat} onChange={setStat} options={tested.map((one) => [one.stat, COUNT_NAMES[one.stat]])} />}</header>
      <div className="live-shots__teams">
        <TeamLine key={`home ${row.stat}`} stat={row.stat} name={homeName} tone="home" expected={row.home} />
        <TeamLine key={`away ${row.stat}`} stat={row.stat} name={awayName} tone="away" expected={row.away} />
      </div>
      <p className="habit-note">Rättvist odds är där spelet går jämnt ut enligt vår räkning. Ett högre odds hos spelbolaget är inte i sig ett bra spel: när vi räknade på samma sätt på flest hörnor träffade Unibets odds bättre än vi. Chanserna är testade på 969 matcher, men inte mot odds på tacklingar och inkast. Inspark och båda lagen ihop klarade inte testet.</p>
    </div>
  );
}

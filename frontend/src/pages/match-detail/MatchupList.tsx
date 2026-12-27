import { useState } from 'react';
import { MatchupEvaluation } from '../../components/MatchupEvaluation';
import { whose } from '../../components/SignalCard';
import type { MatchupEntry } from '../../domain/types';

const FIRST = 5;
const number = (value: number) => value.toLocaleString('sv-SE', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

/** The older ranking for one match: the first few each way, the rest behind a button. A match has up to 180 of them. */
export function MatchupList({ rows }: { rows: MatchupEntry[] }) {
  const [all, setAll] = useState(false);
  const sides = (['OVER', 'UNDER'] as const).map((condition) => ({ condition, rows: rows.filter((row) => row.condition === condition) })).filter((side) => side.rows.length);
  const window = rows.find((row) => row.rankingWindowMatches !== null)?.rankingWindowMatches;
  return (
    <>
      <div className="matchup-lists">
        {sides.map((side) => (
          <section key={side.condition} aria-label={side.condition === 'OVER' ? 'Fler än snittet' : 'Färre än snittet'}>
            <h3><span>{side.condition === 'OVER' ? 'Fler än snittet' : 'Färre än snittet'}</span><small>Poäng</small></h3>
            <ol>
              {side.rows.slice(0, all ? undefined : FIRST).map((row) => (
                <li key={row.entryKey}>
                  <p><strong>{row.statLabel ?? row.statKey}</strong><span>{[whose(row), row.periodLabel ?? row.period].filter(Boolean).join(' · ')}{row.leagueBaseline !== null && `. Ligans snitt ${number(row.leagueBaseline)}`}</span></p>
                  <b>{row.score === null ? '—' : number(row.score)}</b>
                  <MatchupEvaluation signal={row} />
                </li>
              ))}
            </ol>
          </section>
        ))}
      </div>
      {!all && sides.some((side) => side.rows.length > FIRST) && <button type="button" className="builder-more" onClick={() => setAll(true)}>Visa alla {rows.length}</button>}
      <p className="habit-note">Den äldre rankingen av var lagens statistik skiljer sig från ligan{window ? `, räknad på lagens ${window} senaste matcher` : ''}. Poängen är en rangordning, inte en chans.</p>
    </>
  );
}

import { useState } from 'react';
import { keeps, type GoalRow } from '../../domain/goal-bets';
import { fairOdds, share } from '../../domain/habits';

const FIRST = 8;
const odds = (value: number) => value.toLocaleString('sv-SE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** The chance of each bet, what it ought to pay, what Unibet pays and what Unibet keeps. Give it a key per choice, so that a new choice starts short. */
export function FairOddsTable({ rows }: { rows: GoalRow[] }) {
  const [all, setAll] = useState(false);
  if (!rows.length) return <p className="habit-note">Unibet har inga sådana odds på matchen just nu.</p>;
  return (
    <>
      <div className="bet-table goal-bets__table">
        <table>
          <thead><tr><th scope="col">Spel</th><th scope="col">Chans</th><th scope="col">Borde vara</th><th scope="col">Unibet</th><th scope="col">Avgift</th></tr></thead>
          <tbody>
            {(all ? rows : rows.slice(0, FIRST)).map((row, index) => {
              const kept = keeps(row);
              return (
                <tr key={`${row.group ?? ''}${row.name}${index}`}>
                  <th scope="row">{row.name}{row.group && <span>{row.group}</span>}</th>
                  <td>{row.chance < 0.005 ? 'under 1 %' : share(row.chance)}</td>
                  <td><strong>{fairOdds(row.chance)}</strong></td>
                  <td>{row.odds === null ? '—' : odds(row.odds)}</td>
                  <td>{kept === null ? '—' : `${kept} kr`}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {rows.length > FIRST && !all && <button type="button" className="builder-more" onClick={() => setAll(true)}>Visa alla {rows.length}</button>}
    </>
  );
}

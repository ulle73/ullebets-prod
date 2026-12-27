import { useMemo, useState } from 'react';
import { Choice } from '../../components/Choice';
import { when } from '../../domain/count-bets';
import { useMatchPrices } from '../../data/queries';
import { fitRates, goalRows, halfRows, keeps, scoreGrid, type GoalKind } from '../../domain/goal-bets';
import { fairOdds, share } from '../../domain/habits';

const KINDS: [GoalKind, string][] = [['scores', 'Rätt resultat'], ['goals', 'Antal mål'], ['team', 'Lagens mål'], ['handicap', 'Handikapp'], ['other', 'Övriga']];
const HALVES: [GoalKind, string][] = [['first', 'Första halvlek'], ['second', 'Andra halvlek'], ['break', 'Paus / slut']];
const FIRST = 8;

const odds = (value: number) => value.toLocaleString('sv-SE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** What every goal bet ought to pay, by Unibet's own odds on 1X2 and total goals, and how much Unibet keeps on each. */
export function GoalBetsPanel({ matchKey }: { matchKey: string }) {
  const bets = useMatchPrices(matchKey).data?.goalBets;
  const rates = useMemo(() => (bets ? fitRates(bets) : null), [bets]);
  const [kind, setKind] = useState<GoalKind>('scores');
  const [all, setAll] = useState(false);
  const rows = useMemo(() => {
    if (!bets || !rates) return [];
    return kind === 'first' || kind === 'second' || kind === 'break' ? halfRows(bets, rates, kind) : goalRows(bets, scoreGrid(...rates), kind);
  }, [bets, rates, kind]);
  if (!bets || !rates) return null;
  const shown = all ? rows : rows.slice(0, FIRST);
  return (
    <section id="malspel" className="analytics-panel goal-bets" aria-label="Målspel">
      <header className="analytics-section-title"><h2>Målspel: vad borde oddset vara?</h2></header>
      <p className="habit-note goal-bets__intro">Räknat från Unibets egna odds på 1X2 och antal mål. Där är avgiften lägst. Oddsen hämtades {bets.fetchedAt ? when(bets.fetchedAt) : 'vid okänd tid'} och kan ha ändrats sedan dess.</p>
      <div className="goal-bets__choice"><Choice label="Sorts spel" value={kind} onChange={(value) => { setKind(value); setAll(false); }} options={bets.halves ? [...KINDS.slice(0, 4), ...HALVES, KINDS[4]!] : KINDS} /></div>
      {rows.length ? <div className="bet-table goal-bets__table">
        <table>
          <thead><tr><th scope="col">Spel</th><th scope="col">Chans</th><th scope="col">Borde vara</th><th scope="col">Unibet</th><th scope="col">Avgift</th></tr></thead>
          <tbody>
            {shown.map((row, index) => {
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
      </div> : <p className="habit-note">Unibet har inga sådana odds på matchen just nu.</p>}
      {rows.length > FIRST && !all && <button type="button" className="builder-more" onClick={() => setAll(true)}>Visa alla {rows.length}</button>}
      <p className="habit-note">Avgift är vad Unibet behåller av 100 kr i längden. <strong>Låg avgift betyder inte vinst.</strong> {HALVES.some(([half]) => half === kind)
        ? 'Spelen på halvlekar är prövade på 645 matcher. Paus/fulltid gav 68 kr tillbaka på 100, de andra 87–91.'
        : 'I vårt test på 631 matcher gav de billigaste målspelen 96 kr tillbaka på 100, de dyraste 61. Skillnaden beror mest på sorten och på höga odds.'}</p>
    </section>
  );
}

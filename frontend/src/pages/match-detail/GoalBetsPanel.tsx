import { useMemo, useState } from 'react';
import { Choice } from '../../components/Choice';
import { when } from '../../domain/count-bets';
import { useMatchPrices } from '../../data/queries';
import { fitRates, goalRows, halfRows, scoreGrid, type GoalKind } from '../../domain/goal-bets';
import { FairOddsTable } from './FairOddsTable';

const KINDS: [GoalKind, string][] = [['scores', 'Rätt resultat'], ['goals', 'Antal mål'], ['team', 'Lagens mål'], ['handicap', 'Handikapp'], ['other', 'Övriga']];
const HALVES: [GoalKind, string][] = [['first', 'Första halvlek'], ['second', 'Andra halvlek'], ['break', 'Paus / slut']];

/** What every goal bet ought to pay, by Unibet's own odds on 1X2 and total goals, and how much Unibet keeps on each. */
export function GoalBetsPanel({ matchKey }: { matchKey: string }) {
  const bets = useMatchPrices(matchKey).data?.goalBets;
  const rates = useMemo(() => (bets ? fitRates(bets) : null), [bets]);
  const [kind, setKind] = useState<GoalKind>('scores');
  const rows = useMemo(() => {
    if (!bets || !rates) return [];
    return kind === 'first' || kind === 'second' || kind === 'break' ? halfRows(bets, rates, kind) : goalRows(bets, scoreGrid(...rates), kind);
  }, [bets, rates, kind]);
  if (!bets || !rates) return null;
  return (
    <section id="malspel" className="analytics-panel goal-bets" aria-label="Målspel">
      <header className="analytics-section-title"><h2>Målspel: vad borde oddset vara?</h2></header>
      <p className="habit-note goal-bets__intro">Räknat från Unibets egna odds på 1X2 och antal mål. Där är avgiften lägst. Oddsen hämtades {bets.fetchedAt ? when(bets.fetchedAt) : 'vid okänd tid'} och kan ha ändrats sedan dess.</p>
      <div className="goal-bets__choice"><Choice label="Sorts spel" value={kind} onChange={setKind} options={bets.halves ? [...KINDS.slice(0, 4), ...HALVES, KINDS[4]!] : KINDS} /></div>
      <FairOddsTable key={kind} rows={rows} />
      <p className="habit-note">Avgift är vad Unibet behåller av 100 kr i längden. <strong>Låg avgift betyder inte vinst.</strong> {HALVES.some(([half]) => half === kind)
        ? 'Spelen på halvlekar är prövade på 645 matcher. Paus/fulltid gav 68 kr tillbaka på 100, de andra 87–91.'
        : 'I vårt test på 631 matcher gav de billigaste målspelen 96 kr tillbaka på 100, de dyraste 61. Skillnaden beror mest på sorten och på höga odds.'}</p>
    </section>
  );
}

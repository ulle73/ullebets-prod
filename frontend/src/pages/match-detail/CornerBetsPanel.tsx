import { useMemo, useState } from 'react';
import { Choice } from '../../components/Choice';
import { useMatchPrices } from '../../data/queries';
import { cornerRows, fitCorners, type CornerKind } from '../../domain/corner-bets';
import { when } from '../../domain/count-bets';
import { FairOddsTable } from './FairOddsTable';

const KINDS: [CornerKind, string][] = [['total', 'Antal hörnor'], ['team', 'Lagens hörnor'], ['most', 'Flest hörnor'], ['handicap', 'Handikapp'], ['first', 'Första halvlek'], ['second', 'Andra halvlek']];

/** What every corner bet ought to pay, by Unibet's own most even corner lines, and how much Unibet keeps on each. */
export function CornerBetsPanel({ matchKey }: { matchKey: string }) {
  const bets = useMatchPrices(matchKey).data?.cornerBets;
  const grid = useMemo(() => (bets ? fitCorners(bets) : null), [bets]);
  const [kind, setKind] = useState<CornerKind>('total');
  const rows = useMemo(() => (bets && grid ? cornerRows(bets, grid, kind) : []), [bets, grid, kind]);
  if (!bets || !grid) return null;
  return (
    <section id="hornspel" className="analytics-panel goal-bets" aria-label="Hörnspel">
      <header className="analytics-section-title"><h2>Hörnspel: vad borde oddset vara?</h2></header>
      <p className="habit-note goal-bets__intro">Räknat från Unibets jämnaste odds på antal hörnor, i matchen och för varje lag. Oddsen hämtades {bets.fetchedAt ? when(bets.fetchedAt) : 'vid okänd tid'} och kan ha ändrats sedan dess.</p>
      <div className="goal-bets__choice"><Choice label="Sorts hörnspel" value={kind} onChange={setKind} options={KINDS} /></div>
      <FairOddsTable key={kind} rows={rows} />
      <p className="habit-note">Avgift är vad Unibet behåller av 100 kr i längden. <strong>Låg avgift betyder inte vinst.</strong> I vårt test på 611 matcher gav över och under omkring 90 kr tillbaka på 100, flest hörnor 82–85 och handikapp 78.</p>
    </section>
  );
}

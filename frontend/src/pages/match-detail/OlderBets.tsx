import { formatClv, formatExpectedRoi, formatMarket, formatOdds, formatProbability } from '../../domain/formatters';
import type { AutoSelection, ForwardResult } from '../../domain/types';

const OUTCOMES: Record<string, string> = { win: 'Vinst', loss: 'Förlust', push: 'Pengarna tillbaka' };

/** One row for each bet of the older models: what they took, and how it went once that is known. */
export function OlderBets({ selections, results, homeName, awayName }: { selections: AutoSelection[]; results: ForwardResult[]; homeName: string; awayName: string }) {
  const left = new Set(results);
  const bets: Array<{ selection?: AutoSelection; result?: ForwardResult }> = selections.map((selection) => {
    const result = results.find((row) => left.has(row) && ((row.selectionKey && row.selectionKey === selection.selectionKey) || (row.predictionKey && row.predictionKey === selection.predictionKey)));
    if (!result) return { selection };
    left.delete(result);
    return { selection, result };
  });
  bets.push(...[...left].map((result) => ({ result })));
  if (!bets.length) return null;
  return (
    <section className="analytics-panel analytics-panel--padded" aria-label="Äldre modellers spel">
      <header className="analytics-section-title"><h2>Äldre modellers spel</h2><span>Simulering</span></header>
      <div className="analytics-evidence-list">
        {bets.map(({ selection, result }, index) => {
          const bet = selection ?? result!;
          const outcome = result?.settlementResult;
          const team = bet.scope === 'home' ? homeName : bet.scope === 'away' ? awayName : null;
          const price = selection?.selectedOdds ?? result?.savedOdds ?? null;
          const facts = [
            `Odds ${price === null ? 'saknas' : formatOdds(price)}`,
            selection && selection.predictedWinProbability !== null && `modellens chans ${formatProbability(selection.predictedWinProbability)}`,
            selection && selection.expectedRoiUnits !== null && `EV ${formatExpectedRoi(selection.expectedRoiUnits)}`,
          ].filter(Boolean).join(' · ');
          return (
            <article className={`analytics-evidence-row older-bet${outcome === 'win' ? ' analytics-evidence-row--settled' : ''}`} key={index}>
              <div>
                <strong>{bet.direction === 'over' ? 'Över' : 'Under'} {bet.lineValue?.toLocaleString('sv-SE') ?? '—'} {formatMarket(bet.statKey, null, null).toLocaleLowerCase('sv-SE')}{bet.period && bet.period !== 'ALL' ? ` · ${formatMarket(null, bet.period, null)}` : ''}{team ? ` · ${team}` : ''}</strong>
                <small>{facts}</small>
              </div>
              <div className="older-bet__result">
                <strong>{outcome ? OUTCOMES[outcome] ?? outcome : 'Inte avgjort'}{outcome && result.actualValue !== null ? `, det blev ${result.actualValue.toLocaleString('sv-SE')}` : ''}</strong>
                {result?.officialClv && <small>CLV {formatClv(result.clvPct)}</small>}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
